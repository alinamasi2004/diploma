from rest_framework.permissions import BasePermission

from apps.users.models import UserRole


class CanViewOrder(BasePermission):
    """Object-level: only customer, assigned master, or support can view an order."""

    def has_object_permission(self, request, view, obj):
        u = request.user
        if not u or not u.is_authenticated:
            return False
        if u.is_support:
            return True
        if u.id == obj.customer_id:
            return True
        if obj.master_id and u.id == obj.master_id:
            return True
        # Masters can browse the published list separately. Detail requires participation.
        return False
