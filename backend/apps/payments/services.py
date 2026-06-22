"""Escrow flow (новый lifecycle):
- create_pending_payment при создании заказа
- hold_payment: заказчик оплачивает (после назначения мастера)
- capture_payment_and_schedule_payout: при подтверждении заказчиком
- refund_full / refund_partial: для споров и отмен
Все операции идемпотентны.
"""
import logging
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.common.exceptions import DomainError

from .models import Payment, Payout, PaymentStatus, PayoutStatus
from .providers import get_payment_provider

logger = logging.getLogger('homeservice.payments')


def create_pending_payment(order) -> Payment:
    payment, _ = Payment.objects.get_or_create(
        order=order,
        defaults={
            'customer': order.customer,
            'amount': order.price,
            'status': PaymentStatus.PENDING,
        },
    )
    return payment


def hold_payment(order) -> Payment:
    """Замораживает средства на эскроу. Идемпотентен и устойчив к race-condition."""
    # Сначала гарантируем что строка Payment существует
    payment, _ = Payment.objects.get_or_create(
        order=order,
        defaults={
            'customer': order.customer,
            'amount': order.price,
            'status': PaymentStatus.PENDING,
        },
    )

    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        if payment.status == PaymentStatus.HELD:
            return payment
        if payment.status == PaymentStatus.CAPTURED:
            return payment
        if payment.status not in (PaymentStatus.PENDING, PaymentStatus.FAILED):
            raise DomainError(f'Нельзя заморозить платёж из статуса {payment.status}.')

        provider = get_payment_provider()
        try:
            res = provider.hold(payment.amount, order.id)
        except Exception:
            logger.exception('Provider hold failed for order %s', order.id)
            payment.status = PaymentStatus.FAILED
            payment.save(update_fields=['status', 'updated_at'])
            raise DomainError('Не удалось заморозить средства (ошибка платёжного провайдера).')

        if not res or not res.success:
            payment.status = PaymentStatus.FAILED
            payment.save(update_fields=['status', 'updated_at'])
            raise DomainError('Не удалось заморозить средства.')

        payment.provider_payment_id = res.provider_payment_id or ''
        payment.status = PaymentStatus.HELD
        payment.held_at = timezone.now()
        existing_meta = payment.metadata if isinstance(payment.metadata, dict) else {}
        new_meta = res.metadata if isinstance(res.metadata, dict) else {}
        payment.metadata = {**existing_meta, **new_meta}
        payment.save(update_fields=[
            'provider_payment_id', 'status', 'held_at', 'metadata', 'updated_at',
        ])
    return payment


def initiate_hold(order) -> Payment:
    """Обратная совместимость."""
    return hold_payment(order)


def capture_payment_and_schedule_payout(order) -> Payout:
    """При подтверждении заказа. Идемпотентен по capture и по payout."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(order=order)
        if payment.status == PaymentStatus.CAPTURED:
            existing = Payout.objects.filter(order=order).exclude(status=PayoutStatus.CANCELLED).first()
            if existing:
                return existing
        elif payment.status != PaymentStatus.HELD:
            raise DomainError(f'Нельзя списать из статуса {payment.status}.')
        else:
            provider = get_payment_provider()
            res = provider.capture(payment.provider_payment_id)
            if not res or not res.success:
                raise DomainError('Не удалось списать средства с эскроу.')
            payment.status = PaymentStatus.CAPTURED
            payment.captured_at = timezone.now()
            payment.save(update_fields=['status', 'captured_at', 'updated_at'])

        payout, created = Payout.objects.get_or_create(
            order=order,
            defaults={
                'master': order.master,
                'amount': payment.amount,
                'status': PayoutStatus.SCHEDULED,
                'scheduled_at': timezone.now(),
            },
        )

    if created:
        from .tasks import scheduled_payout
        scheduled_payout.delay(payout.id)
    return payout


def refund_full(order) -> Payment:
    """Полный возврат. Идемпотентен."""
    if not Payment.objects.filter(order=order).exists():
        return None
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(order=order)
        if payment.status == PaymentStatus.REFUNDED:
            return payment
        if payment.status not in (PaymentStatus.HELD, PaymentStatus.CAPTURED):
            return payment

        provider = get_payment_provider()
        res = provider.refund(payment.provider_payment_id, payment.amount)
        if not res or not res.success:
            raise DomainError('Не удалось выполнить возврат.')
        payment.status = PaymentStatus.REFUNDED
        payment.refunded_amount = payment.amount
        payment.refunded_at = timezone.now()
        payment.save()

        Payout.objects.filter(
            order=order, status__in=[PayoutStatus.PENDING, PayoutStatus.SCHEDULED],
        ).update(status=PayoutStatus.CANCELLED)
    return payment


def refund_partial(order, customer_amount: Decimal, master_amount: Decimal) -> Payment:
    """Частичный возврат + выплата мастеру."""
    payout_to_schedule = None
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(order=order)
        if payment.status == PaymentStatus.PARTIALLY_REFUNDED:
            return payment
        if payment.status not in (PaymentStatus.HELD, PaymentStatus.CAPTURED):
            raise DomainError(f'Нельзя выполнить частичный возврат из статуса {payment.status}.')
        if customer_amount + master_amount > payment.amount + Decimal('0.01'):
            raise DomainError('Сумма разделения превышает сумму на эскроу.')

        provider = get_payment_provider()
        if customer_amount > 0:
            res = provider.refund(payment.provider_payment_id, customer_amount)
            if not res or not res.success:
                raise DomainError('Не удалось выполнить частичный возврат.')

        payment.refunded_amount = customer_amount
        payment.status = PaymentStatus.PARTIALLY_REFUNDED
        payment.refunded_at = timezone.now()
        payment.save()

        if master_amount > 0 and order.master_id:
            payout, created = Payout.objects.get_or_create(
                order=order,
                defaults={
                    'master': order.master,
                    'amount': master_amount,
                    'status': PayoutStatus.SCHEDULED,
                    'scheduled_at': timezone.now(),
                },
            )
            if not created and payout.status == PayoutStatus.CANCELLED:
                payout.status = PayoutStatus.SCHEDULED
                payout.amount = master_amount
                payout.scheduled_at = timezone.now()
                payout.save()
                created = True
            if created:
                payout_to_schedule = payout.id

    if payout_to_schedule:
        from .tasks import scheduled_payout
        scheduled_payout.delay(payout_to_schedule)
    return payment


def pay_master_full(order) -> Payout:
    """Разрешение спора: всё мастеру. Идемпотентно."""
    payout_to_schedule = None
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(order=order)
        if payment.status == PaymentStatus.CAPTURED:
            existing = Payout.objects.filter(order=order).exclude(status=PayoutStatus.CANCELLED).first()
            if existing:
                return existing
        elif payment.status != PaymentStatus.HELD:
            return None
        else:
            provider = get_payment_provider()
            res = provider.capture(payment.provider_payment_id)
            if not res or not res.success:
                raise DomainError('Не удалось списать средства с эскроу.')
            payment.status = PaymentStatus.CAPTURED
            payment.captured_at = timezone.now()
            payment.save(update_fields=['status', 'captured_at', 'updated_at'])

        if not order.master_id:
            return None
        payout, created = Payout.objects.get_or_create(
            order=order,
            defaults={
                'master': order.master,
                'amount': payment.amount,
                'status': PayoutStatus.SCHEDULED,
                'scheduled_at': timezone.now(),
            },
        )
        if created:
            payout_to_schedule = payout.id

    if payout_to_schedule:
        from .tasks import scheduled_payout
        scheduled_payout.delay(payout_to_schedule)
    return payout
