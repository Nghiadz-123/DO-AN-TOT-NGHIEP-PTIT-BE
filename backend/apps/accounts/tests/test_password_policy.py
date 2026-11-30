"""Chính sách mật khẩu (accounts/validators.py): độ phức tạp, không giống tên tài khoản, không dùng lại trong 30 ngày."""
from datetime import timedelta

import pytest
from django.contrib.auth.hashers import check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.accounts.models import PasswordHistory, User
from apps.accounts.validators import UsernameNotInPasswordValidator
from conftest import PASSWORD

pytestmark = pytest.mark.django_db

REGISTER = '/api/v1/candidate/register/'
CHANGE_PASSWORD = '/api/v1/auth/change-password/'
RECENTLY_USED = 'Mật khẩu này đã được dùng trong 30 ngày gần đây. Vui lòng chọn mật khẩu khác.'
CONTAINS_USERNAME = 'Mật khẩu không được giống hoặc chứa tên tài khoản (phần trước @ của email).'


def register(api_client, password, email='cuc.le@example.com'):
    return api_client.post(
        REGISTER, {'full_name': 'Lê Thị Cúc', 'email': email, 'password': password}, format='json'
    )


def change_password(client, current, new):
    return client.post(CHANGE_PASSWORD, {'current_password': current, 'new_password': new}, format='json')


# ------------------------------------------------------------------------------------- độ dài + độ phức tạp
@pytest.mark.parametrize(
    ('password', 'message'),
    [
        ('Ab1!xyz', 'Mật khẩu phải có ít nhất 8 ký tự.'),
        ('secure-pass!2026', 'Mật khẩu phải chứa ít nhất một chữ in hoa.'),
        ('Secure-pass!', 'Mật khẩu phải chứa ít nhất một chữ số.'),
        ('SecurePass2026', 'Mật khẩu phải chứa ít nhất một ký tự đặc biệt.'),
        ('Secure pass 2026', 'Mật khẩu phải chứa ít nhất một ký tự đặc biệt.'),  # dấu cách không tính
        ('kho-doan-2026', 'Mật khẩu phải chứa ít nhất một chữ in hoa.'),
        ('khodoanlam', 'Mật khẩu phải chứa ít nhất một chữ in hoa, một chữ số và một ký tự đặc biệt.'),
    ],
)
def test_register_rejects_password_breaking_rules(api_client, password, message):
    res = register(api_client, password)

    assert res.status_code == 400
    assert message in res.data['errors']['password']
    assert not User.objects.filter(email='cuc.le@example.com').exists()


@pytest.mark.parametrize('password', ['Kho-doan-2026', 'Đà-Lạt#2026', 'Mua_He@9x'])
def test_register_accepts_password_meeting_rules(api_client, password):
    assert register(api_client, password).status_code == 201


# ------------------------------------------------------------------------------------- tên tài khoản (email)
@pytest.mark.parametrize(
    'password',
    [
        'Cuc.Le@2026',  # chứa phần trước @
        'CUCLE#2026x',  # không phân biệt hoa thường, bỏ dấu chấm
        'Cuc.Le@example.com',  # trùng nguyên email
    ],
)
def test_register_rejects_password_containing_username(api_client, password):
    res = register(api_client, password, email='Cuc.Le@Example.com')

    assert res.status_code == 400
    assert CONTAINS_USERNAME in res.data['errors']['password']


def test_short_username_only_blocks_exact_match():
    validator = UsernameNotInPasswordValidator()
    user = User(email='an@test.com')

    validator.validate('Bánh-an!2026', user=user)  # "an" < 3 ký tự: chứa thì vẫn được
    with pytest.raises(ValidationError):
        validator.validate('A.N', user=user)


def test_change_password_rejects_password_containing_username(employer_client):  # email: owner@acme.test
    res = change_password(employer_client, PASSWORD, 'Owner#2026')

    assert res.status_code == 400
    assert res.data['errors'] == {'new_password': [CONTAINS_USERNAME]}


def test_change_password_errors_are_attached_to_new_password(employer_client):
    res = change_password(employer_client, PASSWORD, '123')

    assert res.status_code == 400
    assert set(res.data['errors']) == {'new_password'}


# ------------------------------------------------------------------------------------- không dùng lại trong 30 ngày
def test_registration_does_not_create_password_history(api_client):
    assert register(api_client, PASSWORD).status_code == 201
    assert not PasswordHistory.objects.exists()


def test_change_password_stores_previous_password_hashed(employer_client, recruiter):
    assert change_password(employer_client, PASSWORD, 'Mat-khau-moi-2026').status_code == 200

    entry = PasswordHistory.objects.get(user=recruiter.user)
    assert entry.password != PASSWORD
    assert check_password(PASSWORD, entry.password)


def test_cannot_reuse_password_used_within_30_days(employer_client):
    assert change_password(employer_client, PASSWORD, 'Mat-khau-moi-2026').status_code == 200

    res = change_password(employer_client, 'Mat-khau-moi-2026', PASSWORD)

    assert res.status_code == 400
    assert res.data['errors'] == {'new_password': [RECENTLY_USED]}


def test_cannot_reuse_any_password_from_recent_changes(employer_client):
    passwords = [PASSWORD, 'Mat-khau-hai-2026', 'Mat-khau-ba-2026']
    for current, new in zip(passwords, passwords[1:]):
        assert change_password(employer_client, current, new).status_code == 200

    for old in passwords[:2]:
        assert change_password(employer_client, passwords[-1], old).data['errors'] == {'new_password': [RECENTLY_USED]}


def test_can_reuse_password_after_30_days(employer_client, recruiter):
    assert change_password(employer_client, PASSWORD, 'Mat-khau-moi-2026').status_code == 200
    PasswordHistory.objects.filter(user=recruiter.user).update(replaced_at=timezone.now() - timedelta(days=31))

    res = change_password(employer_client, 'Mat-khau-moi-2026', PASSWORD)

    assert res.status_code == 200
    # bản ghi quá 30 ngày bị dọn, chỉ còn mật khẩu vừa bị thay
    entry = PasswordHistory.objects.get(user=recruiter.user)
    assert check_password('Mat-khau-moi-2026', entry.password)


def test_current_password_counts_as_recently_used(recruiter):
    """Mật khẩu hiện tại bị chặn ở mọi nơi gọi validate_password (vd. form đổi mật khẩu của Django Admin)."""
    with pytest.raises(ValidationError) as exc:
        validate_password(PASSWORD, user=recruiter.user)

    assert exc.value.messages == [RECENTLY_USED]
