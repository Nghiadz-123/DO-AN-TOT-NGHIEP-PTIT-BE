import io
import re
import time
from datetime import datetime, timedelta
from types import SimpleNamespace
from urllib.parse import unquote, urlsplit

import pytest
from django.core import signing
from django.utils import timezone
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from apps.applications import cv_links, services, signals
from apps.applications.exports import DATETIME_FORMAT, HEADER_ROW, HEADERS
from apps.applications.models import Application, ApplicationStatusHistory
from apps.candidates.models import CandidateProfile
from apps.catalog.models import Location
from apps.jobs import services as job_services
from common.exceptions import BusinessError

pytestmark = pytest.mark.django_db

APPS = '/api/v1/employer/applications/'
EXPORT = f'{APPS}export/'


def url(application, action=None):
    return f'{APPS}{application.id}/' + (f'{action}/' if action else '')


# ---------------------------------------------------------------- danh sách & chi tiết
def test_list_is_scoped_to_company(employer_client, make_job, make_application, other_recruiter):
    own = make_application(make_job())
    other_job = make_job(company=other_recruiter.company, created_by=other_recruiter.user)
    foreign = make_application(other_job)

    res = employer_client.get(APPS)

    assert res.status_code == 200
    assert [a['id'] for a in res.data['results']] == [str(own.id)]
    assert employer_client.get(url(foreign)).status_code == 404
    assert employer_client.post(url(foreign, 'status'), {'status': 'screening'}, format='json').status_code == 404


def test_list_filters(employer_client, make_job, make_application):
    job_a, job_b = make_job(title='A'), make_job(title='B')
    make_application(job_a, full_name='Nguyễn Văn An')
    make_application(job_a, full_name='Lê Thị Cúc', statuses=['screening'])
    make_application(job_b, full_name='Phạm Minh Đức', statuses=['rejected'])

    def names(query):
        return sorted(a['candidate']['full_name'] for a in employer_client.get(APPS + query).data['results'])

    assert names(f'?job={job_a.id}') == ['Lê Thị Cúc', 'Nguyễn Văn An']
    assert names('?status=applied,screening') == ['Lê Thị Cúc', 'Nguyễn Văn An']
    assert names('?status=rejected') == ['Phạm Minh Đức']
    assert names('?q=cúc') == ['Lê Thị Cúc']
    assert employer_client.get(APPS + '?status=unknown').status_code == 400


def test_list_ordering_by_applied_at(employer_client, make_job, make_application):
    job = make_job()
    first = make_application(job, full_name='Nộp trước')
    second = make_application(job, full_name='Nộp sau')
    Application.objects.filter(pk=first.pk).update(created_at=second.created_at.replace(year=2025))

    def ids(query):
        return [a['id'] for a in employer_client.get(APPS + query).data['results']]

    assert ids('') == [str(second.id), str(first.id)]  # mặc định: mới nộp nhất
    assert ids('?ordering=applied_at') == [str(first.id), str(second.id)]
    assert ids('?ordering=-applied_at') == [str(second.id), str(first.id)]


def test_list_item_shape(employer_client, make_job, make_application):
    make_application(make_job(title='Python Developer'), full_name='Nguyễn Văn An')

    item = employer_client.get(APPS).data['results'][0]

    assert item['job']['title'] == 'Python Developer'
    assert item['candidate']['full_name'] == 'Nguyễn Văn An'
    assert item['cv']['original_filename'] == 'CV Nguyễn Văn An.pdf'
    assert item['status'] == 'applied'
    assert item['allowed_transitions'] == ['screening', 'interview', 'rejected']
    assert item['applied_at']


def test_detail_includes_history_cover_letter_and_cv_url(employer_client, make_job, make_application):
    application = make_application(make_job(), statuses=['screening'])

    res = employer_client.get(url(application))

    assert res.status_code == 200
    assert [(h['from_status'], h['to_status']) for h in res.data['status_history']] == [
        (None, 'applied'), ('applied', 'screening'),
    ]
    assert res.data['cv_download_url'].endswith(f'/api/v1/employer/applications/{application.id}/cv/')
    assert {'summary', 'cover_letter', 'rejection_reason'} <= set(res.data['candidate']) | set(res.data)


# ---------------------------------------------------------------- pipeline
def test_move_through_pipeline_records_history(employer_client, make_job, make_application, recruiter):
    application = make_application(make_job())

    for status in ['screening', 'interview', 'offer', 'hired']:
        res = employer_client.post(url(application, 'status'), {'status': status, 'note': f'-> {status}'}, format='json')
        assert res.status_code == 200, res.data
        assert res.data['status'] == status

    assert res.data['allowed_transitions'] == []
    last = res.data['status_history'][-1]
    assert (last['from_status'], last['to_status'], last['note']) == ('offer', 'hired', '-> hired')
    assert last['changed_by']['id'] == str(recruiter.user.id)


def test_invite_to_interview_directly_from_applied(employer_client, make_job, make_application):
    application = make_application(make_job())

    res = employer_client.post(url(application, 'status'), {'status': 'interview'}, format='json')

    assert res.status_code == 200


@pytest.mark.parametrize(
    'statuses, target',
    [([], 'offer'), ([], 'hired'), (['screening'], 'screening'), (['screening', 'interview', 'offer', 'hired'], 'rejected')],
)
def test_invalid_transitions(employer_client, make_job, make_application, statuses, target):
    application = make_application(make_job(), statuses=statuses)

    res = employer_client.post(url(application, 'status'), {'status': target}, format='json')

    assert res.status_code == 409
    assert res.data['code'] == 'invalid_status_transition'


@pytest.mark.parametrize('target', ['applied', 'withdrawn'])
def test_employer_cannot_set_candidate_only_statuses(employer_client, make_job, make_application, target):
    application = make_application(make_job())

    res = employer_client.post(url(application, 'status'), {'status': target}, format='json')

    assert res.status_code == 400


def test_reject_with_reason_then_reopen(employer_client, make_job, make_application):
    application = make_application(make_job())

    rejected = employer_client.post(
        url(application, 'status'), {'status': 'rejected', 'rejection_reason': 'Thiếu kinh nghiệm'}, format='json'
    ).data
    assert (rejected['status'], rejected['rejection_reason']) == ('rejected', 'Thiếu kinh nghiệm')
    assert rejected['allowed_transitions'] == ['screening']

    reopened = employer_client.post(url(application, 'status'), {'status': 'screening'}, format='json').data
    assert (reopened['status'], reopened['rejection_reason']) == ('screening', '')


def test_closed_job_applications_can_still_be_processed(employer_client, make_job, make_application):
    job = make_job()
    application = make_application(job)
    job_services.close_job(job, by=None)

    assert employer_client.post(url(application, 'status'), {'status': 'screening'}, format='json').status_code == 200


# ---------------------------------------------------------------- đánh giá & CV
def test_rate_application(employer_client, make_job, make_application):
    application = make_application(make_job())

    assert employer_client.patch(url(application), {'recruiter_rating': 4}, format='json').data['recruiter_rating'] == 4
    assert employer_client.patch(url(application), {'recruiter_rating': 6}, format='json').status_code == 400
    assert employer_client.patch(url(application), {'recruiter_rating': None}, format='json').data['recruiter_rating'] is None


def test_download_cv(employer_client, make_job, make_application):
    application = make_application(make_job(), full_name='Nguyễn Văn An')

    inline = employer_client.get(url(application, 'cv'))
    attachment = employer_client.get(url(application, 'cv') + '?download=1')

    assert inline.status_code == 200
    assert inline['Content-Type'] == 'application/pdf'
    assert inline['Content-Disposition'].startswith('inline')
    assert b''.join(inline.streaming_content) == b'%PDF-1.4 test cv'
    assert attachment['Content-Disposition'].startswith('attachment')
    assert "filename*=utf-8''CV%20Nguy%E1%BB%85n" in attachment['Content-Disposition']


def test_cv_file_missing_returns_404(employer_client, make_job, make_application):
    application = make_application(make_job())
    application.cv.file.delete(save=False)

    res = employer_client.get(url(application, 'cv'))

    assert res.status_code == 404


# ---------------------------------------------------------------- xuất Excel
def read_export(response):
    """(sheet, các dòng dữ liệu dạng {tên cột: giá trị}) của file Excel trả về."""
    sheet = load_workbook(io.BytesIO(response.content)).active
    header = [cell.value for cell in sheet[HEADER_ROW]]
    rows = [dict(zip(header, values)) for values in sheet.iter_rows(min_row=HEADER_ROW + 1, values_only=True)]
    return sheet, rows


def export_filename(response):
    disposition = response['Content-Disposition']
    assert disposition.startswith('attachment')
    return unquote(disposition.split("filename*=utf-8''")[1])


def test_export_excel_file(employer_client, make_job, make_application, recruiter):
    job = make_job(title='Python Developer')
    an = make_application(job, full_name='Nguyễn Văn An', headline='Backend Developer')
    cuc = make_application(job, full_name='Lê Thị Cúc')
    services.rate_application(an, rating=4)
    services.change_status(cuc, to_status='rejected', by=recruiter.user, rejection_reason='Thiếu kinh nghiệm')
    CandidateProfile.objects.filter(pk=an.candidate_id).update(
        location=Location.objects.get(name='Hà Nội'), current_level='staff'
    )
    Application.objects.filter(pk=an.pk).update(created_at=cuc.created_at - timedelta(days=1))  # An nộp trước
    an.refresh_from_db()

    res = employer_client.get(EXPORT)

    assert res.status_code == 200
    assert res['Content-Type'] == 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    assert re.fullmatch(rf'Danh sách ứng viên - ACME - {timezone.localdate():%d-%m-%Y} \d{{2}}h\d{{2}}\.xlsx',
                        export_filename(res))  # có giờ xuất: mỗi lần xuất một tên, Excel mở được cả file mới lẫn cũ
    sheet, rows = read_export(res)
    assert sheet['A1'].value == 'DANH SÁCH ỨNG VIÊN'
    assert sheet['A2'].value == 'Công ty: ACME · Tin tuyển dụng: Tất cả · Trạng thái: Tất cả'
    assert sheet['A3'].value.startswith('Tổng số: 2 hồ sơ · Xuất lúc: ')
    assert ' · Link "Xem CV" mở được đến ' in sheet['A3'].value
    assert [cell.value for cell in sheet[HEADER_ROW]] == list(HEADERS)

    by_name = {row['Họ và tên']: row for row in rows}
    applied_at = by_name['Nguyễn Văn An'].pop('Ngày nộp')
    assert abs(applied_at - timezone.localtime(an.created_at).replace(tzinfo=None)) < timedelta(seconds=1)
    assert isinstance(by_name['Nguyễn Văn An'].pop('Cập nhật trạng thái'), datetime)
    assert by_name['Nguyễn Văn An'] == {
        'STT': 2, 'Email': an.candidate.user.email, 'Họ và tên': 'Nguyễn Văn An',
        'Số điện thoại': '0912345678', 'Vị trí ứng tuyển': 'Python Developer', 'Trạng thái': 'Mới ứng tuyển',
        'Đánh giá (sao)': 4, 'Tiêu đề hồ sơ': 'Backend Developer', 'Kinh nghiệm (năm)': 2,
        'Cấp bậc hiện tại': 'Nhân viên', 'Tỉnh/thành phố': 'Hà Nội', 'CV đã nộp': 'CV', 'Lý do từ chối': None,
        'Xem CV': 'Xem CV',
    }
    assert (by_name['Lê Thị Cúc']['Trạng thái'], by_name['Lê Thị Cúc']['Lý do từ chối']) == ('Từ chối', 'Thiếu kinh nghiệm')
    date_cell = sheet.cell(row=HEADER_ROW + 1, column=HEADERS.index('Ngày nộp') + 1)
    assert date_cell.number_format == DATETIME_FORMAT
    # Cột cuối "Xem CV": link mở thẳng file CV (không cần đăng nhập), dòng 2 là hồ sơ của An
    assert HEADERS[-1] == 'Xem CV'
    cv_link = sheet.cell(row=HEADER_ROW + 2, column=len(HEADERS))
    assert cv_link.hyperlink.target.startswith('http://testserver/api/v1/cv-links/')
    assert cv_link.font.underline == 'single'


CV_LINKS = '/api/v1/cv-links/'


def cv_link_paths(response):
    """Đường dẫn của các link "Xem CV" trong file Excel, theo thứ tự dòng."""
    sheet, _ = read_export(response)
    cells = sheet.iter_rows(min_row=HEADER_ROW + 1, min_col=len(HEADERS), max_col=len(HEADERS))
    return [urlsplit(cell.hyperlink.target).path for (cell,) in cells]


def test_cv_link_opens_cv_without_login(employer_client, api_client, make_job, make_application):
    """Bấm link trong Excel mở tab mới chưa đăng nhập: trình duyệt hiện ngay file CV của đúng ứng viên đó."""
    job = make_job()
    an = make_application(job, full_name='Nguyễn Văn An')
    cuc = make_application(job, full_name='Lê Thị Cúc')
    Application.objects.filter(pk=an.pk).update(created_at=cuc.created_at - timedelta(days=1))  # dòng 1 là Cúc

    cuc_link, an_link = cv_link_paths(employer_client.get(EXPORT))
    inline = api_client.get(an_link)
    attachment = api_client.get(an_link + '?download=1')

    assert inline.status_code == 200
    assert inline['Content-Type'] == 'application/pdf'
    assert inline['Content-Disposition'].startswith('inline')  # trình duyệt hiện CV, không tải về
    assert "filename*=utf-8''CV%20Nguy%E1%BB%85n" in inline['Content-Disposition']
    assert b''.join(inline.streaming_content) == b'%PDF-1.4 test cv'
    assert attachment['Content-Disposition'].startswith('attachment')
    assert "filename*=utf-8''CV%20L%C3%AA" in api_client.get(cuc_link)['Content-Disposition']


def test_cv_link_rejects_forged_or_expired_token(api_client, make_job, make_application, monkeypatch, settings):
    application = make_application(make_job())
    link = cv_links.path(application)
    token = cv_links.make_token(application)

    # Token bị sửa hoặc ký cho việc khác (salt khác): không hợp lệ
    tampered = token[:-1] + ('A' if token[-1] != 'A' else 'B')
    for bad in (tampered, signing.dumps(str(application.pk), salt='other'), 'abc'):
        res = api_client.get(f'{CV_LINKS}{bad}/')
        assert (res.status_code, res.data['detail']) == (404, 'Link xem CV không hợp lệ.')

    # Quá CV_LINK_MAX_AGE_DAYS ngày kể từ lúc xuất file: hết hạn. Chỉ đổi đồng hồ của django.core.signing.
    settings.CV_LINK_MAX_AGE_DAYS = 7
    now = time.time()
    monkeypatch.setattr(signing, 'time', SimpleNamespace(time=lambda: now + 6 * 24 * 3600))
    assert api_client.get(link).status_code == 200
    monkeypatch.setattr(signing, 'time', SimpleNamespace(time=lambda: now + 8 * 24 * 3600))
    expired = api_client.get(link)
    assert (expired.status_code, expired.data['code']) == (410, 'cv_link_expired')


def test_cv_link_of_deleted_job_returns_404(api_client, make_job, make_application):
    application = make_application(make_job())
    link = cv_links.path(application)
    application.job.soft_delete()

    res = api_client.get(link)

    assert (res.status_code, res.data['detail']) == (404, 'Hồ sơ không còn tồn tại.')


def test_export_uses_list_filters_and_ordering(employer_client, make_job, make_application):
    job_a, job_b = make_job(title='Backend (Python/Django)'), make_job(title='B')
    older = make_application(job_a, full_name='Nguyễn Văn An')
    newer = make_application(job_a, full_name='Lê Thị Cúc', statuses=['screening'])
    make_application(job_a, full_name='Trần Văn Bình', statuses=['rejected'])
    make_application(job_b, full_name='Phạm Minh Đức')
    Application.objects.filter(pk=older.pk).update(created_at=newer.created_at.replace(year=2025))

    def names(query):
        return [row['Họ và tên'] for row in read_export(employer_client.get(EXPORT + query))[1]]

    assert names(f'?job={job_a.id}&status=applied,screening') == ['Lê Thị Cúc', 'Nguyễn Văn An']
    assert names(f'?job={job_a.id}&status=applied,screening&ordering=applied_at') == ['Nguyễn Văn An', 'Lê Thị Cúc']
    assert names('?q=đức') == ['Phạm Minh Đức']
    assert names('?status=hired') == []

    res = employer_client.get(f'{EXPORT}?job={job_a.id}&status=applied,screening&q=cúc')
    sheet, _ = read_export(res)
    assert sheet['A2'].value == ('Công ty: ACME · Tin tuyển dụng: Backend (Python/Django) · '
                                 'Trạng thái: Mới ứng tuyển, Đang sàng lọc · Từ khóa: cúc')
    assert sheet['A3'].value.startswith('Tổng số: 1 hồ sơ')
    # Ký tự không hợp lệ trong tên file ("/") được thay bằng khoảng trắng
    expected = f'Danh sách ứng viên - Backend (Python Django) - {timezone.localdate():%d-%m-%Y} '
    assert export_filename(res).startswith(expected)


def test_export_has_every_company_application_without_pagination(
    employer_client, make_job, make_application, other_recruiter, django_assert_max_num_queries
):
    job = make_job()
    for i in range(21):  # nhiều hơn page_size mặc định (20) của API danh sách
        make_application(job, full_name=f'Ứng viên {i}')
    other_job = make_job(company=other_recruiter.company, created_by=other_recruiter.user)
    make_application(other_job, full_name='Ứng viên công ty khác')

    with django_assert_max_num_queries(3):  # không truy vấn thêm theo từng hồ sơ (kể cả link "Xem CV")
        res = employer_client.get(EXPORT)

    sheet, rows = read_export(res)
    assert [row['STT'] for row in rows] == list(range(1, 22))
    assert 'Ứng viên công ty khác' not in {row['Họ và tên'] for row in rows}
    assert sheet.auto_filter.ref == f'A{HEADER_ROW}:{get_column_letter(len(HEADERS))}{HEADER_ROW + 21}'
    assert sheet.freeze_panes == f'C{HEADER_ROW + 1}'


def test_export_writes_candidate_input_as_plain_text(employer_client, make_job, make_application):
    formula = '=HYPERLINK("http://evil.test","Xem CV")'
    make_application(make_job(), full_name=formula, headline='Dev\x0bOps\x1f')

    res = employer_client.get(EXPORT)

    assert res.status_code == 200
    sheet, rows = read_export(res)
    name = sheet.cell(row=HEADER_ROW + 1, column=HEADERS.index('Họ và tên') + 1)
    assert (name.value, name.data_type) == (formula, 's')  # văn bản, không phải công thức
    assert rows[0]['Tiêu đề hồ sơ'] == 'DevOps'  # bỏ ký tự điều khiển file .xlsx không chấp nhận


def test_export_validates_filters_and_requires_employer(employer_client, candidate_client):
    res = employer_client.get(EXPORT + '?status=unknown')

    assert res.status_code == 400
    assert res.data['code'] == 'validation_error'
    assert candidate_client.get(EXPORT).status_code == 403


def test_export_accepts_file_accept_header(employer_client):
    """Swagger UI gửi Accept là kiểu file: vẫn trả file (không 406), lỗi vẫn là JSON."""
    xlsx = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

    assert employer_client.get(EXPORT, HTTP_ACCEPT=xlsx).status_code == 200
    error = employer_client.get(EXPORT + '?status=unknown', HTTP_ACCEPT=xlsx)
    assert (error.status_code, error['Content-Type']) == (400, 'application/json')


# ---------------------------------------------------------------- dashboard
def test_dashboard(employer_client, make_job, make_application):
    job = make_job()
    make_job(publish=False)
    make_application(job)
    make_application(job, statuses=['screening'])
    make_application(job, statuses=['rejected'])

    res = employer_client.get('/api/v1/employer/dashboard/')

    assert res.status_code == 200
    assert res.data['jobs'] == {'total': 2, 'draft': 1, 'published': 1, 'paused': 0, 'closed': 0, 'expired': 0}
    stats = res.data['applications']
    assert (stats['total'], stats['applied'], stats['screening'], stats['rejected'], stats['new_last_7_days']) == (3, 1, 1, 1, 3)
    assert len(res.data['recent_applications']) == 3


# ---------------------------------------------------------------- service nộp hồ sơ (API ứng viên dùng ở giai đoạn sau)
def test_submit_application_rules(make_job, make_candidate):
    job = make_job()
    profile, cv = make_candidate()

    application = services.submit_application(candidate=profile, job=job, cv=cv, cover_letter='  Xin chào  ')
    job.refresh_from_db()
    assert application.cover_letter == 'Xin chào'
    assert job.application_count == 1
    assert ApplicationStatusHistory.objects.filter(application=application, to_status='applied').exists()

    with pytest.raises(BusinessError, match='đã ứng tuyển'):
        services.submit_application(candidate=profile, job=job, cv=cv)

    _, other_cv = make_candidate()
    with pytest.raises(BusinessError, match='CV không hợp lệ'):
        services.submit_application(candidate=profile, job=make_job(), cv=other_cv)

    draft = make_job(publish=False)
    with pytest.raises(BusinessError, match='không còn nhận hồ sơ'):
        services.submit_application(candidate=profile, job=draft, cv=cv)
    assert Application.objects.count() == 1


def test_application_events_are_sent(make_job, make_candidate, recruiter, django_capture_on_commit_callbacks):
    received = []

    def on_submitted(sender, application, **kwargs):
        received.append(('submitted', application.status))

    def on_changed(sender, application, from_status, to_status, **kwargs):
        received.append(('changed', from_status, to_status))

    signals.application_submitted.connect(on_submitted)
    signals.application_status_changed.connect(on_changed)
    try:
        profile, cv = make_candidate()
        with django_capture_on_commit_callbacks(execute=True):
            application = services.submit_application(candidate=profile, job=make_job(), cv=cv)
        with django_capture_on_commit_callbacks(execute=True):
            services.change_status(application, to_status='screening', by=recruiter.user)
    finally:
        signals.application_submitted.disconnect(on_submitted)
        signals.application_status_changed.disconnect(on_changed)

    assert received == [('submitted', 'applied'), ('changed', 'applied', 'screening')]
