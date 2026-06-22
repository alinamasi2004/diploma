"""Dispute domain service.

- Open a dispute (only over an in-progress / work-marked-done / assigned order).
- Assign N judges (default 3) — masters with role=master, verified=True,
  completed_orders_count > 0, not customer or master of the order.
- Each judge votes once; on majority (2 out of 3) the dispute resolves and
  the order moves into the matching resolved_* status, with payment side-effects.
"""
from collections import Counter

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.common.exceptions import DomainError
from apps.orders.models import Order, OrderStatus
from apps.profiles.models import MasterProfile
from apps.users.models import User, UserRole

from .models import Dispute, DisputeJudge, DisputeStatus, DisputeResolution


DISPUTE_VALID_FROM = {
    OrderStatus.ASSIGNED,
    OrderStatus.IN_PROGRESS,
    OrderStatus.WORK_MARKED_DONE,
}


def open_dispute(*, order: Order, opened_by, reason: str, comment: str = '') -> Dispute:
    if opened_by.id not in (order.customer_id, order.master_id):
        raise DomainError('Спор могут открыть только участники заказа.')

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if hasattr(order, 'dispute') and order.dispute is not None:
            raise DomainError('По этому заказу спор уже открыт.')
        if order.status not in DISPUTE_VALID_FROM:
            raise DomainError(f'Нельзя открыть спор по заказу в статусе {order.status}.')

        dispute = Dispute.objects.create(
            order=order,
            opened_by=opened_by,
            reason=reason or 'Unspecified',
            comment=comment,
            status=DisputeStatus.OPENED,
        )

        # Update order
        order.status = OrderStatus.DISPUTE_OPENED
        order.dispute_opened_at = timezone.now()
        order.save(update_fields=['status', 'dispute_opened_at', 'updated_at'])

        # Assign judges
        judges = _select_judges(order, settings.DISPUTE_JUDGES_COUNT)
        for j in judges:
            DisputeJudge.objects.create(dispute=dispute, master=j)
        if judges:
            dispute.status = DisputeStatus.VOTING
            dispute.save(update_fields=['status'])

    # Notify judges
    from apps.notifications.services import notify_user
    for j in judges:
        notify_user(
            j, type_='judge_assigned',
            title='Вы выбраны судьёй по спору',
            body=f'У вас есть голос по спору №{dispute.id}.',
            payload={'dispute_id': dispute.id, 'order_id': order.id},
        )
    return dispute


def _select_judges(order: Order, count: int):
    """Pick `count` master users qualified to judge this dispute.

    Constraints:
    - role = master
    - is_active, not blocked, master_profile.is_verified, completed_orders_count > 0
    - not the order's customer/master
    """
    qs = (
        User.objects
        .filter(role=UserRole.MASTER, is_active=True, is_blocked=False)
        .exclude(id__in=[order.customer_id, order.master_id or 0])
        .filter(master_profile__is_verified=True, master_profile__completed_orders_count__gt=0)
        .order_by('-master_profile__arbitration_score', '-master_profile__completed_orders_count')
    )
    judges = list(qs[:count])
    if len(judges) < count:
        # Fallback: relax verified/completed constraints so the MVP keeps moving.
        fallback = (
            User.objects.filter(role=UserRole.MASTER, is_active=True, is_blocked=False)
            .exclude(id__in=[order.customer_id, order.master_id or 0])
            .exclude(id__in=[j.id for j in judges])
            .order_by('id')
        )
        for u in fallback[: (count - len(judges))]:
            judges.append(u)
    return judges


def cast_vote(*, dispute_id: int, voter, vote: str, comment: str = '') -> Dispute:
    if vote not in DisputeResolution.values:
        raise DomainError('Некорректный голос.')

    with transaction.atomic():
        dispute = Dispute.objects.select_for_update().get(pk=dispute_id)
        if dispute.status != DisputeStatus.VOTING:
            raise DomainError('Спор не открыт для голосования.')
        try:
            row = DisputeJudge.objects.select_for_update().get(dispute=dispute, master=voter)
        except DisputeJudge.DoesNotExist:
            raise DomainError('Вы не назначены судьёй по этому спору.')
        if row.vote:
            raise DomainError('Вы уже проголосовали.')

        row.vote = vote
        row.comment = comment
        row.voted_at = timezone.now()
        row.save(update_fields=['vote', 'comment', 'voted_at'])

        # Check for majority
        votes = list(
            DisputeJudge.objects.filter(dispute=dispute).exclude(vote__isnull=True).values_list('vote', flat=True)
        )
        total_judges = DisputeJudge.objects.filter(dispute=dispute).count()
        majority = total_judges // 2 + 1

        counter = Counter(votes)
        if counter:
            top_vote, top_count = counter.most_common(1)[0]
            if top_count >= majority:
                _resolve(dispute, top_vote)
    dispute.refresh_from_db()
    return dispute


def _resolve(dispute: Dispute, resolution: str) -> None:
    """Apply resolution to order and payments. Called inside a transaction."""
    from apps.orders.services import force_resolve_order
    from apps.payments.services import refund_full, refund_partial, pay_master_full

    dispute.status = DisputeStatus.RESOLVED
    dispute.resolution = resolution
    dispute.resolved_at = timezone.now()
    dispute.save(update_fields=['status', 'resolution', 'resolved_at'])

    order = dispute.order

    if resolution == DisputeResolution.PAY_MASTER:
        force_resolve_order(order, OrderStatus.RESOLVED_PAID)
        pay_master_full(order)
    elif resolution == DisputeResolution.PARTIAL_REFUND:
        force_resolve_order(order, OrderStatus.RESOLVED_PARTIAL)
        # 50/50 split for the MVP
        half = (order.price / 2).quantize(order.price)
        refund_partial(order, customer_amount=half, master_amount=order.price - half)
    elif resolution == DisputeResolution.FULL_REFUND:
        force_resolve_order(order, OrderStatus.RESOLVED_REFUND)
        refund_full(order)

    from apps.notifications.services import notify_user
    res_label = {
        'pay_master': 'выплата мастеру',
        'partial_refund': 'частичный возврат',
        'full_refund': 'полный возврат',
    }.get(resolution, resolution)
    notify_user(
        order.customer, type_='dispute_resolved',
        title='Спор разрешён',
        body=f'Заказ №{order.id}: {res_label}.',
        payload={'order_id': order.id, 'resolution': resolution},
    )
    if order.master_id:
        notify_user(
            order.master, type_='dispute_resolved',
            title='Спор разрешён',
            body=f'Заказ №{order.id}: {res_label}.',
            payload={'order_id': order.id, 'resolution': resolution},
        )


def support_resolve_dispute(*, dispute_id: int, operator, resolution: str, comment: str = ''):
    """Ручное разрешение спора поддержкой (для зависших случаев).

    Пишет SupportActionLog. Использует тот же _resolve, что и автоматический путь.
    """
    from apps.common.exceptions import DomainError
    from apps.support.models import SupportActionLog, SupportActionType
    from apps.users.models import UserRole

    if not operator or not operator.is_authenticated or operator.role != UserRole.SUPPORT:
        raise DomainError('Требуется роль поддержки.')

    valid = {
        DisputeResolution.PAY_MASTER: SupportActionType.PAY_MASTER,
        DisputeResolution.PARTIAL_REFUND: SupportActionType.PARTIAL_REFUND,
        DisputeResolution.FULL_REFUND: SupportActionType.FULL_REFUND,
    }
    if resolution not in valid:
        raise DomainError('Некорректное решение.')

    with transaction.atomic():
        dispute = Dispute.objects.select_for_update().get(pk=dispute_id)
        if dispute.status == DisputeStatus.RESOLVED:
            raise DomainError('Спор уже разрешён.')

        order = dispute.order
        previous_status = order.status

        _resolve(dispute, resolution)

        SupportActionLog.objects.create(
            support_operator=operator,
            order=order,
            dispute=dispute,
            action_type=valid[resolution],
            comment=comment or 'Ручное разрешение зависшего спора',
            previous_status=previous_status,
            new_status=order.status,
            metadata={'via': 'support_resolve_dispute'},
        )
    return dispute
