from functools import cached_property

from apps.accounts.models import UserRole
from common.permissions import RolePermission

from .selectors import get_candidate_profile


class IsCandidate(RolePermission):
    role = UserRole.CANDIDATE
    message = 'Chức năng này chỉ dành cho ứng viên.'

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        candidate = get_candidate_profile(request.user)
        if candidate is None:
            self.message = 'Tài khoản ứng viên chưa có hồ sơ. Vui lòng liên hệ quản trị viên.'
            return False
        request.candidate = candidate
        return True


class CandidateAccessMixin:
    permission_classes = [IsCandidate]

    @cached_property
    def candidate(self):
        return self.request.candidate
