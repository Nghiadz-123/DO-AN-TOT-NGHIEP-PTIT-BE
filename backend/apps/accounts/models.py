from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.utils import timezone

from common.models import UUIDModel, choices_constraint
from common.validators import phone_validator

from .managers import UserManager


class UserRole(models.TextChoices):
    CANDIDATE = 'candidate', 'Ứng viên'
    EMPLOYER = 'employer', 'Nhà tuyển dụng'
    ADMIN = 'admin', 'Quản trị viên'


class User(UUIDModel, AbstractBaseUser, PermissionsMixin):
    """Đăng nhập bằng email. Hồ sơ theo vai trò nằm ở app tương ứng (employers.Recruiter, ...)."""

    email = models.EmailField('email', max_length=254, unique=True)
    full_name = models.CharField('họ tên', max_length=150, blank=True)
    phone = models.CharField('số điện thoại', max_length=20, blank=True, validators=[phone_validator])
    role = models.CharField('vai trò', max_length=20, choices=UserRole.choices)
    is_active = models.BooleanField('đang hoạt động', default=True)
    is_staff = models.BooleanField('quyền vào trang quản trị', default=False)
    email_verified_at = models.DateTimeField('xác thực email lúc', null=True, blank=True)
    created_at = models.DateTimeField('ngày tạo', default=timezone.now, editable=False)
    updated_at = models.DateTimeField('ngày cập nhật', auto_now=True)
    deleted_at = models.DateTimeField('ngày xóa', null=True, blank=True, editable=False)

    objects = UserManager()

    # Mật khẩu (đã băm) ngay trước lần set_password() chưa lưu; khi save(), PasswordHistoryValidator
    # (accounts/validators.py) ghi nó vào password_history. Không phải cột trong DB.
    previous_password_hash = ''

    USERNAME_FIELD = 'email'
    EMAIL_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']

    class Meta:
        db_table = 'users'
        verbose_name = 'người dùng'
        verbose_name_plural = 'người dùng'
        ordering = ['-created_at']
        constraints = [choices_constraint('role', UserRole, 'ck_users_role')]

    def __str__(self):
        return self.email

    def set_password(self, raw_password):
        if self._password is None:  # chưa có mật khẩu mới nào đang chờ lưu: giữ lại mật khẩu đang dùng
            self.previous_password_hash = self.password
        super().set_password(raw_password)

    def get_full_name(self):
        return self.full_name or self.email

    def get_short_name(self):
        return self.get_full_name()

    @property
    def is_employer(self):
        return self.role == UserRole.EMPLOYER


class PasswordHistory(models.Model):
    """Mật khẩu cũ (đã băm) của tài khoản, ghi lúc bị thay: chặn dùng lại mật khẩu trong N ngày gần đây.

    Ghi / dọn bởi PasswordHistoryValidator (accounts/validators.py); bản ghi quá N ngày bị xóa ở lần đổi kế tiếp.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_history')
    password = models.CharField('mật khẩu cũ (đã băm)', max_length=128)
    replaced_at = models.DateTimeField('bị thay lúc', default=timezone.now)

    class Meta:
        db_table = 'password_history'
        verbose_name = 'lịch sử mật khẩu'
        verbose_name_plural = 'lịch sử mật khẩu'
        ordering = ['-replaced_at']
        indexes = [models.Index(fields=['user', 'replaced_at'], name='idx_password_history_user')]

    def __str__(self):
        return f'{self.user_id} @ {self.replaced_at:%Y-%m-%d %H:%M}'
