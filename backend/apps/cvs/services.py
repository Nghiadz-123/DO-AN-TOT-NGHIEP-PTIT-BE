import logging
import re
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from apps.candidates.models import CandidateProfile
from common.exceptions import BusinessError
from common.utils import file_sha256, send_on_commit

from . import builder_docx, parsers, signals
from .models import CV, CVBuilderDocument, CVMimeType, CVParseStatus
from .tasks import enqueue_parse

logger = logging.getLogger(__name__)

TITLE_MAX_LENGTH = 150
FILENAME_MAX_LENGTH = 255
REPARSABLE_STATUSES = (CVParseStatus.PENDING, CVParseStatus.FAILED)
FILE_MISSING_MESSAGE = 'Không tìm thấy file CV. Vui lòng tải lên lại.'
UNEXPECTED_ERROR_MESSAGE = 'Đã có lỗi khi đọc CV. Vui lòng thử lại sau hoặc tải lên file khác.'

_WHITESPACE = re.compile(r'\s+')


@transaction.atomic
def upload_cv(
    *, candidate, file, mime_type: str, title: str = '', is_default: bool = False, language: str = ''
) -> CV:
    _lock_candidate(candidate.pk)
    if CV.objects.filter(candidate=candidate).count() >= settings.CANDIDATE_MAX_CVS:
        raise BusinessError(
            f'Bạn chỉ được lưu tối đa {settings.CANDIDATE_MAX_CVS} CV. Hãy xóa bớt CV cũ trước khi tải lên.',
            code='cv_limit_reached',
        )
    file_hash = file_sha256(file)
    duplicate = CV.objects.filter(candidate=candidate, file_hash=file_hash).first()
    if duplicate is not None:
        raise BusinessError(
            f'CV này đã được tải lên trước đó với tên "{duplicate.title}".', code='duplicate_cv', status_code=409
        )

    current_default = CV.objects.filter(candidate=candidate, is_default=True)
    make_default = is_default or not current_default.exists()
    if make_default:
        current_default.update(is_default=False, updated_at=timezone.now())

    original_filename = _clean_filename(file.name)
    cv = CV(
        candidate=candidate,
        title=_clean_title(title) or _title_from_filename(original_filename),
        original_filename=original_filename,
        mime_type=mime_type,
        file_size=file.size,
        file_hash=file_hash,
        language=language,
        is_default=make_default,
    )
    cv.file.save(original_filename, file, save=False)
    try:
        cv.save()
    except Exception:
        cv.file.delete(save=False)
        raise
    enqueue_parse(cv)
    send_on_commit(signals.cv_uploaded, sender=CV, cv=cv)
    return cv


@transaction.atomic
def save_builder_cv(*, candidate, content: dict) -> CVBuilderDocument:
    if not builder_docx.has_content(content):
        raise BusinessError(
            'Hãy điền họ tên và ít nhất một mục (giới thiệu, kinh nghiệm, học vấn, kỹ năng hoặc dự án) trước khi lưu.',
            code='builder_cv_empty',
        )
    _lock_candidate(candidate.pk)
    document = CVBuilderDocument.objects.filter(candidate=candidate).first() or CVBuilderDocument(candidate=candidate)
    document.content = content

    data = builder_docx.render_docx(content)
    docx_file = ContentFile(data, name=f'{_title_filename(builder_docx.cv_title(content))}.docx')
    title = builder_docx.cv_title(content)
    cv = CV.objects.filter(pk=document.cv_id).first() if document.cv_id else None

    if cv is not None and cv.file_hash == file_sha256(docx_file):
        pass
    elif cv is not None and not cv.applications.exists():
        _replace_cv_file(cv, docx_file, title)
    else:
        cv = upload_cv(candidate=candidate, file=docx_file, mime_type=CVMimeType.DOCX, title=title)
    document.cv = cv
    document.save()
    return document


def _replace_cv_file(cv: CV, file, title: str) -> None:
    file_hash = file_sha256(file)
    duplicate = CV.objects.filter(candidate_id=cv.candidate_id, file_hash=file_hash).exclude(pk=cv.pk).first()
    if duplicate is not None:
        raise BusinessError(
            f'Nội dung này trùng với CV "{duplicate.title}" bạn đã có.', code='duplicate_cv', status_code=409
        )
    old_storage, old_name = cv.file.storage, cv.file.name
    cv.file.save(file.name, file, save=False)
    cv.title = title
    cv.original_filename = _clean_filename(file.name)
    cv.mime_type = CVMimeType.DOCX
    cv.file_size = file.size
    cv.file_hash = file_hash
    cv.language = ''
    cv.parse_status = CVParseStatus.PENDING
    cv.parse_error = ''
    cv.raw_text = ''
    cv.parsed_data = None
    cv.parsed_at = None
    cv.save()
    if old_name and old_name != cv.file.name:
        transaction.on_commit(lambda: old_storage.delete(old_name), robust=True)
    enqueue_parse(cv)
    send_on_commit(signals.cv_replaced, sender=CV, cv=cv)


def update_cv(cv: CV, *, title: str) -> CV:
    cv.title = _clean_title(title)
    cv.save(update_fields=['title', 'updated_at'])
    return cv


@transaction.atomic
def set_default_cv(cv: CV) -> CV:
    _lock_candidate(cv.candidate_id)
    cv.refresh_from_db(fields=['is_default'])
    if not cv.is_default:
        CV.objects.filter(candidate_id=cv.candidate_id, is_default=True).update(
            is_default=False, updated_at=timezone.now()
        )
        cv.is_default = True
        cv.save(update_fields=['is_default', 'updated_at'])
    return cv


@transaction.atomic
def delete_cv(cv: CV) -> None:
    _lock_candidate(cv.candidate_id)
    was_default = cv.is_default
    cv.is_default = False
    cv.deleted_at = timezone.now()
    fields = ['is_default', 'deleted_at', 'updated_at']
    if cv.file and not cv.applications.exists():
        storage, name = cv.file.storage, cv.file.name
        transaction.on_commit(lambda: storage.delete(name))
        cv.file = ''
        fields.append('file')
    cv.save(update_fields=fields)

    if was_default:
        successor = CV.objects.filter(candidate_id=cv.candidate_id).order_by('-created_at').first()
        if successor is not None:
            successor.is_default = True
            successor.save(update_fields=['is_default', 'updated_at'])
    send_on_commit(signals.cv_deleted, sender=CV, cv=cv)


@transaction.atomic
def reparse_cv(cv: CV) -> CV:
    if cv.parse_status not in REPARSABLE_STATUSES:
        current = CVParseStatus(cv.parse_status).label
        raise BusinessError(
            f'Không thể bóc tách lại CV đang ở trạng thái "{current}".',
            code='invalid_parse_status',
            status_code=409,
        )
    cv.parse_status = CVParseStatus.PENDING
    cv.parse_error = ''
    cv.save(update_fields=['parse_status', 'parse_error', 'updated_at'])
    enqueue_parse(cv)
    return cv


def parse_cv(cv: CV) -> CV:
    cv.parse_status = CVParseStatus.PROCESSING
    cv.parse_error = ''
    cv.save(update_fields=['parse_status', 'parse_error', 'updated_at'])
    if not cv.file:
        return _mark_parse_failed(cv, FILE_MISSING_MESSAGE)
    try:
        with cv.file.open('rb') as fh:
            extracted = parsers.extract_text(fh, cv.mime_type)
    except parsers.CVParseError as exc:
        return _mark_parse_failed(cv, str(exc))
    except FileNotFoundError:
        return _mark_parse_failed(cv, FILE_MISSING_MESSAGE)
    except Exception:
        logger.exception('Bóc tách CV %s thất bại', cv.pk)
        return _mark_parse_failed(cv, UNEXPECTED_ERROR_MESSAGE)

    cv.raw_text = extracted.text
    cv.parsed_data = parsers.build_parsed_data(extracted)
    cv.language = cv.language or parsers.detect_language(extracted.text)
    cv.parse_status = CVParseStatus.COMPLETED
    cv.parsed_at = timezone.now()
    cv.save(update_fields=['raw_text', 'parsed_data', 'language', 'parse_status', 'parsed_at', 'updated_at'])
    send_on_commit(signals.cv_parsed, sender=CV, cv=cv)
    return cv


def _mark_parse_failed(cv: CV, message: str) -> CV:
    cv.parse_status = CVParseStatus.FAILED
    cv.parse_error = message
    cv.raw_text = ''
    cv.parsed_data = None
    cv.parsed_at = None
    cv.save(update_fields=['parse_status', 'parse_error', 'raw_text', 'parsed_data', 'parsed_at', 'updated_at'])
    return cv


def _lock_candidate(candidate_id) -> None:
    list(CandidateProfile.objects.select_for_update().filter(pk=candidate_id).values_list('pk', flat=True))


def _clean_title(title: str) -> str:
    return _WHITESPACE.sub(' ', title or '').strip()[:TITLE_MAX_LENGTH]


def _title_from_filename(filename: str) -> str:
    return _clean_title(Path(filename).stem.replace('_', ' ')) or 'CV'


def _title_filename(title: str) -> str:
    return f'CV {re.sub(r"[\\/:*?\"<>|]", "", title).strip() or "của tôi"}'[:200]


def _clean_filename(name: str) -> str:
    name = ''.join(ch for ch in Path(name or '').name if ch.isprintable()).strip() or 'cv'
    if len(name) > FILENAME_MAX_LENGTH:
        suffix = Path(name).suffix
        name = name[: FILENAME_MAX_LENGTH - len(suffix)] + suffix
    return name
