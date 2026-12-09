"""Xuất danh sách hồ sơ ứng tuyển ra file Excel (.xlsx) cho nhà tuyển dụng.

`build_applications_xlsx` nhận queryset đã lọc / sắp xếp ở view (cùng bộ lọc với API danh sách) và chỉ đọc các quan hệ
đã select_related trong `selectors.employer_applications` (job, cv, candidate__user, candidate__location): cả file chỉ
tốn một truy vấn, không phân trang.

Dữ liệu do ứng viên tự nhập được ghi an toàn khi mở bằng Excel: chuỗi luôn ở dạng văn bản (tên kiểu "=HYPERLINK(...)"
không thành công thức) và bỏ các ký tự điều khiển mà file .xlsx không chấp nhận.

Cột cuối "Xem CV" là link mở thẳng file CV của ứng viên đó (PDF hiện ngay trên trình duyệt), không cần đăng nhập, dùng
được trong settings.CV_LINK_MAX_AGE_DAYS ngày (xem cv_links.py).
"""
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from io import BytesIO

from django.db.models import QuerySet
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import cv_links
from .models import Application, ApplicationStatus

XLSX_CONTENT_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

# Bố cục sheet: dòng 1 tiêu đề, dòng 2 bộ lọc, dòng 3 tổng số + thời điểm xuất, dòng 4 tên cột, từ dòng 5 là dữ liệu
HEADER_ROW = 4
DATETIME_FORMAT = 'dd/mm/yyyy hh:mm'

_BRAND = '0369A1'  # màu chủ đạo của frontend (--color-primary)
_SIDE = Side(style='thin', color='CBD5E1')
_BORDER = Border(left=_SIDE, right=_SIDE, top=_SIDE, bottom=_SIDE)
_LINK_FONT = Font(color='0563C1', underline='single')  # màu link mặc định của Excel
_FILENAME_UNSAFE = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')


def _local(value):
    """Excel không lưu múi giờ: đổi sang giờ Việt Nam (settings.TIME_ZONE) rồi bỏ tzinfo."""
    return timezone.localtime(value).replace(tzinfo=None) if value else None


@dataclass(frozen=True)
class Column:
    header: str
    width: int
    value: Callable[[Application], object]
    number_format: str | None = None


COLUMNS = (
    Column('Họ và tên', 26, lambda a: a.candidate.user.full_name),
    Column('Email', 30, lambda a: a.candidate.user.email),
    Column('Số điện thoại', 15, lambda a: a.candidate.user.phone, '@'),  # dạng văn bản: giữ số 0 ở đầu
    Column('Vị trí ứng tuyển', 32, lambda a: a.job.title),
    Column('Ngày nộp', 17, lambda a: _local(a.created_at), DATETIME_FORMAT),
    Column('Trạng thái', 19, lambda a: a.get_status_display()),
    Column('Cập nhật trạng thái', 20, lambda a: _local(a.status_changed_at), DATETIME_FORMAT),
    Column('Đánh giá (sao)', 15, lambda a: a.recruiter_rating),
    Column('Tiêu đề hồ sơ', 30, lambda a: a.candidate.headline),
    Column('Kinh nghiệm (năm)', 18, lambda a: a.candidate.years_of_experience),
    Column('Cấp bậc hiện tại', 23, lambda a: a.candidate.get_current_level_display()),
    Column('Tỉnh/thành phố', 18, lambda a: a.candidate.location.name if a.candidate.location else ''),
    Column('CV đã nộp', 28, lambda a: a.cv.title),
    Column('Lý do từ chối', 40, lambda a: a.rejection_reason),
)
CV_LINK_TEXT = 'Xem CV'  # tên cột cuối và chữ trong ô link
HEADERS = ('STT', *(c.header for c in COLUMNS), CV_LINK_TEXT)
WIDTHS = (6, *(c.width for c in COLUMNS), 12)


def build_applications_xlsx(
    applications: QuerySet, *, absolute_url: Callable[[str], str], company_name: str, job_title: str = '',
    statuses: Iterable[str] = (), keyword: str = '',
) -> tuple[bytes, str]:
    """File Excel danh sách hồ sơ, trả về (nội dung file, tên file gợi ý).

    `absolute_url`: thêm tên miền của API vào đường dẫn (request.build_absolute_uri), để link "Xem CV" mở được từ Excel.
    `job_title`, `statuses`, `keyword`: bộ lọc đang áp dụng, ghi ở đầu sheet để người nhận file biết file gồm những
    hồ sơ nào. Thứ tự dòng giữ nguyên thứ tự của `applications`.
    """
    exported_at = timezone.localtime()
    workbook = Workbook()
    workbook.properties.title = 'Danh sách ứng viên'
    workbook.properties.creator = 'Smart ATS'
    sheet = workbook.active
    sheet.title = 'Ứng viên'

    _write(sheet, 1, 1, 'DANH SÁCH ỨNG VIÊN').font = Font(bold=True, size=14, color=_BRAND)
    _write(sheet, 2, 1, _filter_summary(company_name, job_title, statuses, keyword)).font = Font(color='475569')

    for col, (header, width) in enumerate(zip(HEADERS, WIDTHS), start=1):
        cell = _write(sheet, HEADER_ROW, col, header)
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor=_BRAND)
        cell.border = _BORDER
        sheet.column_dimensions[get_column_letter(col)].width = width
    sheet.row_dimensions[HEADER_ROW].height = 22

    count = 0
    for count, application in enumerate(applications.iterator(chunk_size=500), start=1):
        row = HEADER_ROW + count
        _write(sheet, row, 1, count).border = _BORDER
        for col, column in enumerate(COLUMNS, start=2):
            _write(sheet, row, col, column.value(application), number_format=column.number_format).border = _BORDER
        link = _write(sheet, row, len(HEADERS), CV_LINK_TEXT)
        link.hyperlink = absolute_url(cv_links.path(application))
        link.font = _LINK_FONT
        link.border = _BORDER

    summary = (f'Tổng số: {count} hồ sơ · Xuất lúc: {exported_at:%d/%m/%Y %H:%M} · '
               f'Link "{CV_LINK_TEXT}" mở được đến {exported_at + cv_links.max_age():%d/%m/%Y %H:%M}')
    _write(sheet, 3, 1, summary).font = Font(italic=True, color='475569')

    last_column = get_column_letter(len(HEADERS))
    sheet.auto_filter.ref = f'A{HEADER_ROW}:{last_column}{HEADER_ROW + count}'
    sheet.freeze_panes = f'C{HEADER_ROW + 1}'  # cuộn vẫn thấy tên cột, STT và họ tên
    # In: khổ ngang, vừa một trang theo chiều rộng, lặp lại dòng tên cột ở mỗi trang
    sheet.page_setup.orientation = sheet.ORIENTATION_LANDSCAPE
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.print_title_rows = f'{HEADER_ROW}:{HEADER_ROW}'

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue(), _filename(job_title or company_name, exported_at)


def _write(sheet, row, column, value, *, number_format=None):
    """Ghi một ô. Chuỗi luôn là văn bản: openpyxl coi chuỗi bắt đầu bằng "=" là công thức, mà dữ liệu này do ứng
    viên nhập (tên, tiêu đề hồ sơ...) nên không được để Excel thực thi khi nhà tuyển dụng mở file."""
    if isinstance(value, str):
        value = ILLEGAL_CHARACTERS_RE.sub('', value)
    cell = sheet.cell(row=row, column=column, value=value)
    if isinstance(value, str):
        cell.data_type = 's'
    if number_format:
        cell.number_format = number_format
    return cell


def _filter_summary(company_name, job_title, statuses, keyword) -> str:
    labels = dict(ApplicationStatus.choices)
    parts = [
        f'Công ty: {company_name}',
        f'Tin tuyển dụng: {job_title or "Tất cả"}',
        f'Trạng thái: {", ".join(labels.get(s, s) for s in statuses) or "Tất cả"}',
    ]
    if keyword:
        parts.append(f'Từ khóa: {keyword}')
    return ' · '.join(parts)


def _filename(subject: str, exported_at) -> str:
    """'Danh sách ứng viên - <tin hoặc công ty> - 04-12-2026 09h30.xlsx'. Có giờ xuất để mỗi lần xuất một tên khác:
    Excel không mở được hai file trùng tên cùng lúc, file cũ đang mở thì file mới không mở được. Bỏ ký tự không dùng
    được trong tên file Windows / macOS (vd. tin "Backend (Python/Django)")."""
    subject = ' '.join(_FILENAME_UNSAFE.sub(' ', subject).split())[:80].strip()
    stamp = f'{exported_at:%d-%m-%Y %Hh%M}'
    return ' - '.join(part for part in ('Danh sách ứng viên', subject, stamp) if part) + '.xlsx'
