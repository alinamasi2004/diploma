from rest_framework.permissions import BasePermission, SAFE_METHODS

from apps.users.models import UserRole


class IsAuthenticatedAndActive(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.is_active and not u.is_blocked)


class IsCustomer(BasePermission):
    def has_permission(self, request, view):
        return (
            request.user and request.user.is_authenticated
            and request.user.role == UserRole.CUSTOMER
            and not request.user.is_blocked
        )


class IsMaster(BasePermission):
    def has_permission(self, request, view):
        return (
            request.user and request.user.is_authenticated
            and request.user.role == UserRole.MASTER
            and not request.user.is_blocked
        )


class IsSupport(BasePermission):
    def has_permission(self, request, view):
        return (
            request.user and request.user.is_authenticated
            and request.user.role == UserRole.SUPPORT
        )


class IsSupportOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return bool(request.user and request.user.is_authenticated)
        return (
            request.user and request.user.is_authenticated
            and request.user.role == UserRole.SUPPORT
        )
