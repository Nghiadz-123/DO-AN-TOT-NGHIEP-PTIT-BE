import unicodedata
from datetime import timedelta

from django.contrib.auth import password_validation
from django.contrib.auth.hashers import check_password, is_password_usable
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import PasswordHistory


def _category(char: str) -> str:
    return unicodedata.category(char)


def _letters_and_digits(value: str) -> str:
    return ''.join(c for c in value.lower() if _category(c)[0] in 'LN')


def _join_vi(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f'{", ".join(items[:-1])} và {items[-1]}'


class MinimumLengthValidator(password_validation.MinimumLengthValidator):
    def get_error_message(self):
        return f'Mật khẩu phải có ít nhất {self.min_length} ký tự.'

    def get_help_text(self):
        return f'Mật khẩu phải có ít nhất {self.min_length} ký tự.'


class PasswordComplexityValidator:
    RULES = (
        ('một chữ in hoa', lambda c: _category(c) == 'Lu'),
        ('một chữ số', lambda c: _category(c) == 'Nd'),
        ('một ký tự đặc biệt', lambda c: _category(c)[0] in 'PS'),
    )

    def validate(self, password, user=None):
        missing = [label for label, matches in self.RULES if not any(matches(c) for c in password)]
        if missing:
            raise ValidationError(f'Mật khẩu phải chứa ít nhất {_join_vi(missing)}.', code='password_too_simple')

    def get_help_text(self):
        return 'Mật khẩu phải chứa ít nhất một chữ in hoa, một chữ số và một ký tự đặc biệt.'


class UsernameNotInPasswordValidator:
    def __init__(self, min_length=3):
        self.min_length = min_length

    def validate(self, password, user=None):
        email = (getattr(user, 'email', '') or '').strip().lower()
        if not email:
            return
        username = _letters_and_digits(email.split('@', 1)[0])
        normalized = _letters_and_digits(password)
        if (
            password.strip().lower() == email
            or (username and normalized == username)
            or (len(username) >= self.min_length and username in normalized)
        ):
            raise ValidationError(
                'Mật khẩu không được giống hoặc chứa tên tài khoản (phần trước @ của email).',
                code='password_contains_username',
            )

    def get_help_text(self):
        return 'Mật khẩu không được giống hoặc chứa tên tài khoản (phần trước @ của email).'


class PasswordHistoryValidator:
    def __init__(self, days=30):
        self.days = days

    def _cutoff(self):
        return timezone.now() - timedelta(days=self.days)

    def validate(self, password, user=None):
        if user is None or not user.password:
            return
        recent = PasswordHistory.objects.filter(user_id=user.pk, replaced_at__gte=self._cutoff())
        used = [user.password, *recent.values_list('password', flat=True)]
        if any(check_password(password, encoded) for encoded in used):
            raise ValidationError(
                f'Mật khẩu này đã được dùng trong {self.days} ngày gần đây. Vui lòng chọn mật khẩu khác.',
                code='password_recently_used',
            )

    def password_changed(self, password, user=None):
        if user is None or user.pk is None:
            return
        PasswordHistory.objects.filter(user_id=user.pk, replaced_at__lt=self._cutoff()).delete()
        previous = getattr(user, 'previous_password_hash', '')
        if previous and is_password_usable(previous):
            PasswordHistory.objects.create(user=user, password=previous)
        user.previous_password_hash = ''

    def get_help_text(self):
        return f'Mật khẩu không được trùng mật khẩu đã dùng trong {self.days} ngày gần đây.'
