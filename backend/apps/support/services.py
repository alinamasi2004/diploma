"""Support domain services.

Every support-side action MUST go through one of these functions, because
each one writes a SupportActionLog entry. There is no untracked path.
"""
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.utils import timezone

from apps.common.exceptions import DomainError
from apps.orders.models import Order, OrderStatus
from apps.orders.services import force_resolve_order, cancel_order
from apps.users.models import UserRole

from .models import (
    EmergencyIncident, EmergencyStatus, EmergencyPriority,
    SupportActionLog, SupportActionType,
)


def _require_support(user) -> None:
    if not user or not user.is_authenticated or user.role != UserRole.SUPPORT:
        raise DomainError('Требуется роль поддержки.')


def create_emergency(*, order: Order, created_by, reason: str, priority: str = 'high') -> EmergencyIncident:
    if created_by.id not in (order.customer_id, order.master_id):
        raise DomainError('Экстренное обращение могут создать только участники заказа.')
    if order.status in (
        OrderStatus.CONFIRMED, OrderStatus.RESOLVED_PAID, OrderStatus.RESOLVED_PARTIAL,
        OrderStatus.RESOLVED_REFUND, OrderStatus.CANCELLED, OrderStatus.BLOCKED,
    ):
        raise DomainError('Заказ уже закрыт.')

    pr = priority if priority in EmergencyPriority.values else EmergencyPriority.HIGH

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        prev_status = order.status
        incident = EmergencyIncident.objects.create(
            order=order,
            created_by=created_by,
            customer=order.customer,
            master_id=order.master_id,
            reason=reason or 'Не указана',
            status=EmergencyStatus.OPEN,
            priority=pr,
            previous_order_status=prev_status,
        )
        # Move order to emergency_flagged if not already terminal/locked
        if order.status not in (OrderStatus.EMERGENCY_FLAGGED, OrderStatus.DISPUTE_OPENED):
            order.status = OrderStatus.EMERGENCY_FLAGGED
            order.emergency_flagged_at = timezone.now()
            order.save(update_fields=['status', 'emergency_flagged_at', 'updated_at'])

    from apps.notifications.services import notify_support_role
    notify_support_role(
        type_='emergency',
        title=f'Emergency on order #{order.id}',
        body=reason[:200],
        payload={'incident_id': incident.id, 'order_id': order.id, 'priority': pr},
    )
    return incident


def take_incident(*, incident_id: int, operator) -> EmergencyIncident:
    _require_support(operator)
    with transaction.atomic():
        incident = EmergencyIncident.objects.select_for_update().get(pk=incident_id)
        if incident.status != EmergencyStatus.OPEN:
            raise DomainError('Обращение не находится в статусе «открыто».')
        incident.status = EmergencyStatus.IN_REVIEW
        incident.support_operator = operator
        incident.save(update_fields=['status', 'support_operator'])
    return incident


def resolve_incident(
    *,
    incident_id: int,
    operator,
    action_type: str,
    comment: str = '',
    refund_split: Optional[dict] = None,
) -> EmergencyIncident:
    """Resolve incident with one of the audited support actions."""
    _require_support(operator)
    if action_type not in SupportActionType.values:
        raise DomainError('Некорректный тип действия.')

    with transaction.atomic():
        incident = EmergencyIncident.objects.select_for_update().get(pk=incident_id)
        if incident.status in (EmergencyStatus.RESOLVED, EmergencyStatus.REJECTED):
            raise DomainError('Обращение уже закрыто.')
        if not incident.support_operator_id:
            incident.support_operator = operator

        order = Order.objects.select_for_update().get(pk=incident.order_id)
        previous_status = order.status

        _apply_action(operator=operator, order=order, incident=incident,
                      action_type=action_type, comment=comment, refund_split=refund_split,
                      previous_status=previous_status)

        incident.status = EmergencyStatus.RESOLVED
        incident.handled_at = timezone.now()
        incident.save(update_fields=['status', 'handled_at', 'support_operator'])

    return incident


def _apply_action(*, operator, order: Order, incident, action_type: str,
                  comment: str, refund_split: Optional[dict], previous_status: str) -> None:
    """Internal: apply the chosen action and write a SupportActionLog row."""
    from apps.payments.services import refund_full, refund_partial, pay_master_full

    new_status = order.status
    metadata: dict = {}

    if action_type == SupportActionType.FULL_REFUND:
        force_resolve_order(order, OrderStatus.RESOLVED_REFUND)
        refund_full(order)
        new_status = OrderStatus.RESOLVED_REFUND

    elif action_type == SupportActionType.PARTIAL_REFUND:
        split = refund_split or {}
        cust = Decimal(str(split.get('customer_amount', float(order.price) / 2)))
        mast = Decimal(str(split.get('master_amount', float(order.price) / 2)))
        force_resolve_order(order, OrderStatus.RESOLVED_PARTIAL)
        refund_partial(order, customer_amount=cust, master_amount=mast)
        new_status = OrderStatus.RESOLVED_PARTIAL
        metadata = {'customer_amount': str(cust), 'master_amount': str(mast)}

    elif action_type == SupportActionType.PAY_MASTER:
        force_resolve_order(order, OrderStatus.RESOLVED_PAID)
        pay_master_full(order)
        new_status = OrderStatus.RESOLVED_PAID

    elif action_type == SupportActionType.BLOCK_MASTER:
        if order.master_id:
            from apps.users.models import User
            m = User.objects.get(pk=order.master_id)
            m.is_blocked = True
            m.blocked_reason = comment or 'Support block'
            m.save(update_fields=['is_blocked', 'blocked_reason', 'updated_at'])
            metadata = {'blocked_user_id': m.id}

    elif action_type == SupportActionType.BLOCK_CUSTOMER:
        from apps.users.models import User
        c = User.objects.get(pk=order.customer_id)
        c.is_blocked = True
        c.blocked_reason = comment or 'Support block'
        c.save(update_fields=['is_blocked', 'blocked_reason', 'updated_at'])
        metadata = {'blocked_user_id': c.id}

    elif action_type == SupportActionType.UNBLOCK_USER:
        target_id = (refund_split or {}).get('user_id')
        if not target_id:
            raise DomainError('Для разблокировки требуется user_id.')
        from apps.users.models import User
        u = User.objects.get(pk=target_id)
        u.is_blocked = False
        u.blocked_reason = ''
        u.save(update_fields=['is_blocked', 'blocked_reason', 'updated_at'])
        metadata = {'unblocked_user_id': u.id}

    elif action_type == SupportActionType.CLOSE_INCIDENT:
        # Если заказ был переведён в emergency_flagged этим обращением — возвращаем его
        # в исходный статус, чтобы он не остался подвешенным.
        prev = incident.previous_order_status if incident else ''
        if (
            order.status == OrderStatus.EMERGENCY_FLAGGED
            and prev
            and prev != OrderStatus.EMERGENCY_FLAGGED
        ):
            order.status = prev
            order.emergency_flagged_at = None
            order.save(update_fields=['status', 'emergency_flagged_at', 'updated_at'])
            new_status = prev
            metadata = {'restored_status': prev}
        else:
            new_status = order.status

    elif action_type == SupportActionType.FORCE_CLOSE_ORDER:
        cancel_order(order, operator, reason=comment)
        new_status = OrderStatus.CANCELLED

    SupportActionLog.objects.create(
        support_operator=operator,
        order=order,
        incident=incident,
        action_type=action_type,
        comment=comment,
        previous_status=previous_status,
        new_status=new_status,
        metadata=metadata,
    )


def support_block_user(*, operator, user_id: int, comment: str = '') -> SupportActionLog:
    """Standalone block (not tied to an incident)."""
    _require_support(operator)
    from apps.users.models import User
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=user_id)
        user.is_blocked = True
        user.blocked_reason = comment or 'Support block'
        user.save(update_fields=['is_blocked', 'blocked_reason', 'updated_at'])
        action_type = (
            SupportActionType.BLOCK_MASTER if user.role == UserRole.MASTER
            else SupportActionType.BLOCK_CUSTOMER
        )
        log = SupportActionLog.objects.create(
            support_operator=operator,
            action_type=action_type,
            comment=comment,
            metadata={'blocked_user_id': user.id},
        )
    return log
