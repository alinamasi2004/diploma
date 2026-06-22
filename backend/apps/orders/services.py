"""Domain service layer for orders. New lifecycle:
created → published → assigned → paid → in_progress → work_marked_done → confirmed
"""
from datetime import timedelta

from django.conf import settings
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db import transaction
from django.utils import timezone

from apps.common.exceptions import DomainError, InvalidStatusTransition
from apps.profiles.models import MasterProfile
from apps.users.models import UserRole

from .models import Order, OrderStatus


# Статусы, после которых оплата уже не имеет смысла (либо уже сделана, либо терминальные).
_POST_PAYMENT_STATUSES = {
    OrderStatus.PAID,
    OrderStatus.IN_PROGRESS,
    OrderStatus.WORK_MARKED_DONE,
    OrderStatus.CONFIRMED,
    OrderStatus.DISPUTE_OPENED,
    OrderStatus.EMERGENCY_FLAGGED,
    OrderStatus.RESOLVED_PAID,
    OrderStatus.RESOLVED_PARTIAL,
    OrderStatus.RESOLVED_REFUND,
    OrderStatus.CANCELLED,
    OrderStatus.BLOCKED,
}


def publish_order(order: Order) -> Order:
    """Сразу публикуем заказ после создания."""
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status == OrderStatus.PUBLISHED:
            return order
        order.status = OrderStatus.PUBLISHED
        order.save(update_fields=['status', 'updated_at'])
    return order


def _check_master_can_take(mp: MasterProfile, order: Order) -> None:
    if not mp.is_configured():
        raise DomainError('Профиль мастера не заполнен: укажите категории, базовую точку и радиус.')
    if not mp.is_available:
        raise DomainError('Мастер сейчас недоступен для заказов.')
    if not mp.categories.filter(pk=order.category_id).exists():
        raise DomainError('Эта категория не указана в вашем профиле.')
    if mp.base_location and order.location:
        max_m = (mp.work_radius_km or 0) * 1000
        in_radius = MasterProfile.objects.filter(
            pk=mp.pk,
            base_location__distance_lte=(order.location, D(m=max_m)),
        ).exists()
        if not in_radius:
            raise DomainError('Заказ находится вне вашего рабочего радиуса.')


def take_order(order_id: int, master_user) -> Order:
    if not getattr(master_user, 'is_authenticated', False) or master_user.role != UserRole.MASTER:
        raise DomainError('Только мастер может принять заказ.')
    if getattr(master_user, 'is_blocked', False):
        raise DomainError('Ваш аккаунт заблокирован.')

    try:
        mp = master_user.master_profile
    except MasterProfile.DoesNotExist:
        raise DomainError('Сначала заполните профиль мастера.')

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        # Мастер может принять заказ, пока он не назначен другому
        # Допустимо взять как PUBLISHED, так и PAID-заказ (если заказчик оплатил вперёд).
        if order.master_id is not None:
            raise DomainError('Заказ уже принят другим мастером.')
        if order.status not in (OrderStatus.PUBLISHED, OrderStatus.PAID, OrderStatus.CREATED):
            raise InvalidStatusTransition('Заказ недоступен для принятия.')
        _check_master_can_take(mp, order)

        order.master = master_user
        # Если заказ уже был оплачен заранее — оставляем PAID, иначе ASSIGNED.
        if order.status != OrderStatus.PAID:
            order.status = OrderStatus.ASSIGNED
        order.assigned_at = timezone.now()
        order.save(update_fields=['master', 'status', 'assigned_at', 'updated_at'])

    from apps.chat.services import ensure_chat_room
    from apps.notifications.services import notify_user
    ensure_chat_room(order)
    notify_user(
        order.customer, type_='order_taken', title='Мастер назначен',
        body=f'Мастер принял заказ №{order.id}. Оплатите заказ, чтобы мастер мог приступить к работе.',
        payload={'order_id': order.id},
    )
    return order


def pay_order(order: Order, by_user) -> Order:
    """Заказчик оплачивает заказ.

    Упрощённая логика: оплатить можно из любого активного статуса до начала работы.
    Если заказ уже был оплачен или ушёл дальше по флоу — возвращаем как есть (идемпотентность).
    """
    if getattr(by_user, 'is_blocked', False):
        raise DomainError('Ваш аккаунт заблокирован.')

    # Быстрая проверка: можно ли вообще платить
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.customer_id != by_user.id:
            raise DomainError('Оплатить заказ может только заказчик.')
        if order.status in _POST_PAYMENT_STATUSES:
            # Уже оплачен / уже дальше / уже закрыт — ничего не делаем
            return order

    # Замораживаем средства через провайдера (mock всегда успешен)
    from apps.payments.services import hold_payment
    hold_payment(order)

    # Переводим заказ в paid
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status in _POST_PAYMENT_STATUSES:
            return order
        order.status = OrderStatus.PAID
        order.paid_at = timezone.now()
        order.save(update_fields=['status', 'paid_at', 'updated_at'])

    from apps.notifications.services import notify_user
    if order.master_id:
        notify_user(
            order.master, type_='order_paid', title='Заказ оплачен',
            body=f'Заказчик оплатил заказ №{order.id}. Можно приступать к работе.',
            payload={'order_id': order.id},
        )
    return order


def start_work(order: Order, by_user) -> Order:
    if getattr(by_user, 'is_blocked', False):
        raise DomainError('Ваш аккаунт заблокирован.')

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.master_id != by_user.id:
            raise DomainError('Только назначенный мастер может начать работу.')
        if order.status != OrderStatus.PAID:
            raise DomainError('Можно начать работу только после оплаты заказа заказчиком.')
        order.status = OrderStatus.IN_PROGRESS
        order.started_at = timezone.now()
        order.save(update_fields=['status', 'started_at', 'updated_at'])

    from apps.notifications.services import notify_user
    notify_user(
        order.customer, type_='work_started', title='Работа начата',
        body=f'Мастер начал работу по заказу №{order.id}.',
        payload={'order_id': order.id},
    )
    return order


def mark_done(order: Order, by_user) -> Order:
    if getattr(by_user, 'is_blocked', False):
        raise DomainError('Ваш аккаунт заблокирован.')

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.master_id != by_user.id:
            raise DomainError('Только назначенный мастер может отметить работу выполненной.')
        if order.status != OrderStatus.IN_PROGRESS:
            raise InvalidStatusTransition('Можно отметить выполненной только заказ в работе.')
        now = timezone.now()
        order.status = OrderStatus.WORK_MARKED_DONE
        order.done_marked_at = now
        order.can_confirm_after = now + timedelta(minutes=settings.CONFIRM_DELAY_MINUTES)
        order.save(update_fields=['status', 'done_marked_at', 'can_confirm_after', 'updated_at'])

    from apps.notifications.services import notify_user
    notify_user(
        order.customer, type_='work_done', title='Работа выполнена мастером',
        body=f'Подтвердите заказ №{order.id} после окончания периода ожидания.',
        payload={'order_id': order.id, 'can_confirm_after': order.can_confirm_after.isoformat()},
    )
    return order


def confirm_by_customer(order: Order, by_user) -> Order:
    if getattr(by_user, 'is_blocked', False):
        raise DomainError('Ваш аккаунт заблокирован.')

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.customer_id != by_user.id:
            raise DomainError('Только заказчик может подтвердить выполнение.')
        if order.status == OrderStatus.CONFIRMED:
            return order
        if order.is_locked_for_completion:
            raise DomainError('Заказ заблокирован спором или экстренным обращением.')
        if order.status != OrderStatus.WORK_MARKED_DONE:
            raise InvalidStatusTransition('Заказ не в статусе ожидания подтверждения.')
        if order.can_confirm_after and timezone.now() < order.can_confirm_after:
            raise DomainError('Период ожидания подтверждения ещё не истёк.')

    from apps.payments.services import capture_payment_and_schedule_payout
    capture_payment_and_schedule_payout(order)

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status == OrderStatus.CONFIRMED:
            return order
        order.status = OrderStatus.CONFIRMED
        order.completed_at = timezone.now()
        order.save(update_fields=['status', 'completed_at', 'updated_at'])

        if order.master_id:
            try:
                mp = order.master.master_profile
                mp.completed_orders_count = mp.completed_orders_count + 1
                mp.save(update_fields=['completed_orders_count'])
            except MasterProfile.DoesNotExist:
                pass

    from apps.notifications.services import notify_user
    if order.master_id:
        notify_user(
            order.master, type_='order_confirmed', title='Заказ подтверждён',
            body=f'Заказчик подтвердил заказ №{order.id}. Выплата запланирована.',
            payload={'order_id': order.id},
        )
    return order


def cancel_order(order: Order, by_user, reason: str = '') -> Order:
    if getattr(by_user, 'is_blocked', False) and not getattr(by_user, 'is_support', False):
        raise DomainError('Ваш аккаунт заблокирован.')

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        is_support = getattr(by_user, 'is_support', False)
        if not is_support:
            if by_user.id != order.customer_id:
                raise DomainError('Отменить заказ может только заказчик или поддержка.')
            if order.status not in (
                OrderStatus.CREATED, OrderStatus.PUBLISHED,
                OrderStatus.ASSIGNED, OrderStatus.PAID,
            ):
                raise DomainError('Заказ нельзя отменить на этом этапе.')

        had_payment = order.status in (OrderStatus.PAID, OrderStatus.ASSIGNED)
        order.status = OrderStatus.CANCELLED
        order.cancelled_at = timezone.now()
        order.save(update_fields=['status', 'cancelled_at', 'updated_at'])

    if had_payment:
        from apps.payments.services import refund_full
        refund_full(order)
    return order


def force_resolve_order(order: Order, target_status: str) -> Order:
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        order.status = target_status
        order.completed_at = timezone.now()
        order.save(update_fields=['status', 'completed_at', 'updated_at'])
    return order
