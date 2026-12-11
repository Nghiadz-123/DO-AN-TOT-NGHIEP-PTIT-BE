from rest_framework.permissions import BasePermission


class RolePermission(BasePermission):
    role = None
    message = 'Bạn không có quyền thực hiện thao tác này.'

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and getattr(user, 'role', None) == self.role)
