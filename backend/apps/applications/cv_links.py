"""Link "Xem CV" trong file Excel danh sách ứng viên: bấm là mở thẳng file CV (PDF hiện ngay trên trình duyệt), không
cần đăng nhập.

Link trỏ tới API công khai `GET cv-links/<token>/`. Không dùng API `employer/applications/{id}/cv/` hay trang chi tiết
hồ sơ trên frontend: frontend giữ phiên đăng nhập theo từng tab (sessionStorage), link bấm từ Excel luôn mở tab mới
chưa đăng nhập nên chỉ thấy trang đăng nhập.

Token ký bằng SECRET_KEY (`django.core.signing`) gồm id hồ sơ và thời điểm tạo: không sửa được id để xem CV của hồ sơ
khác, và hết hạn sau `settings.CV_LINK_MAX_AGE_DAYS` ngày. Đổi lại, ai có file Excel đều mở được CV cho đến khi link
hết hạn.
"""
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.urls import reverse

_SALT = 'applications.cv-link'  # token của link này không dùng được cho chỗ khác ký bằng signing, và ngược lại


class LinkExpired(Exception):
    pass


class LinkInvalid(Exception):
    pass


def max_age() -> timedelta:
    return timedelta(days=settings.CV_LINK_MAX_AGE_DAYS)


def make_token(application) -> str:
    return signing.dumps(str(application.pk), salt=_SALT)


def path(application) -> str:
    """Đường dẫn (chưa có tên miền) của link xem CV một hồ sơ: '/api/v1/cv-links/<token>/'."""
    return reverse('application-cv-link', args=[make_token(application)])


def application_id(token: str) -> str:
    """Id hồ sơ trong token. Ném LinkExpired nếu link quá hạn, LinkInvalid nếu token bị sửa hoặc không phải token
    của link xem CV."""
    try:
        return signing.loads(token, salt=_SALT, max_age=max_age())
    except signing.SignatureExpired as exc:  # lớp con của BadSignature: phải bắt trước
        raise LinkExpired from exc
    except signing.BadSignature as exc:
        raise LinkInvalid from exc
