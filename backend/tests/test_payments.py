"""Payment escrow flow."""
from decimal import Decimal

import pytest
from django.utils import timezone
from datetime import timedelta

pytestmark = pytest.mark.django_db


def test_create_order_creates_pending_payment(auth_client, customer, categories):
    client = auth_client(customer)
    resp = client.post(
        '/api/orders/',
        {
            'category_id': categories['cleaning'].id,
            'title': 'X', 'description': 'Y',
            'address_full': 'addr', 'address_public_area': 'area',
            'latitude': 55.7, 'longitude': 37.6,
            'price': '1000.00',
        }, format='json',
    )
    assert resp.status_code == 201
    from apps.payments.models import Payment, PaymentStatus
    p = Payment.objects.get(order_id=resp.data['id'])
    assert p.status == PaymentStatus.PENDING
    assert p.amount == Decimal('1000.00')


def test_pay_endpoint_holds_and_publishes(auth_client, customer, categories):
    from apps.payments.models import Payment, PaymentStatus
    from apps.orders.models import Order, OrderStatus

    client = auth_client(customer)
    resp = client.post(
        '/api/orders/',
        {
            'category_id': categories['cleaning'].id,
            'title': 'X', 'description': 'Y',
            'address_full': 'addr', 'address_public_area': 'area',
            'latitude': 55.7, 'longitude': 37.6,
            'price': '1500.00',
        }, format='json',
    )
    order_id = resp.data['id']
    resp = client.post(f'/api/orders/{order_id}/pay/')
    assert resp.status_code == 200, resp.content

    p = Payment.objects.get(order_id=order_id)
    assert p.status == PaymentStatus.HELD
    o = Order.objects.get(pk=order_id)
    assert o.status == OrderStatus.PUBLISHED


def test_confirm_captures_payment_and_creates_payout(auth_client, customer, master, order_assigned):
    """Full happy-path: assigned → in_progress → done → confirm → captured + payout."""
    from apps.orders.models import Order
    from apps.payments.models import Payment, Payout, PaymentStatus, PayoutStatus

    client_m = auth_client(master)
    client_m.post(f'/api/orders/{order_assigned.id}/start/')
    client_m.post(f'/api/orders/{order_assigned.id}/mark-done/')

    Order.objects.filter(pk=order_assigned.id).update(
        can_confirm_after=timezone.now() - timedelta(minutes=1),
    )

    client_c = auth_client(customer)
    resp = client_c.post(f'/api/orders/{order_assigned.id}/confirm/')
    assert resp.status_code == 200, resp.content

    p = Payment.objects.get(order_id=order_assigned.id)
    assert p.status == PaymentStatus.CAPTURED
    payouts = Payout.objects.filter(order_id=order_assigned.id)
    assert payouts.count() >= 1
    # Celery task may execute eagerly or asynchronously; we accept SCHEDULED or PAID.
    assert payouts.first().status in (PayoutStatus.SCHEDULED, PayoutStatus.PAID)
