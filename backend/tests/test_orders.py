"""Order lifecycle tests."""
from decimal import Decimal

import pytest

pytestmark = pytest.mark.django_db


def _order_payload(category_id, **overrides):
    payload = {
        'category_id': category_id,
        'title': 'Test order',
        'description': 'Need help.',
        'address_full': 'Tverskaya 7, ap. 42, Moscow',
        'address_public_area': 'Tverskoy',
        'latitude': 55.7600,
        'longitude': 37.6200,
        'price': '3000.00',
    }
    payload.update(overrides)
    return payload


def test_customer_creates_order(auth_client, customer, categories):
    client = auth_client(customer)
    resp = client.post('/api/orders/', _order_payload(categories['cleaning'].id), format='json')
    assert resp.status_code == 201, resp.content
    from apps.orders.models import Order
    o = Order.objects.get(pk=resp.data['id'])
    assert o.customer_id == customer.id
    assert o.status == 'created'  # not yet published


def test_master_cannot_create_order(auth_client, master, categories):
    client = auth_client(master)
    resp = client.post('/api/orders/', _order_payload(categories['cleaning'].id), format='json')
    assert resp.status_code == 403


def test_order_customer_is_taken_from_request_user_not_payload(auth_client, customer, customer2, categories):
    """Submitting customer_id in payload must NOT override request.user."""
    client = auth_client(customer)
    payload = _order_payload(categories['cleaning'].id)
    payload['customer'] = customer2.id
    payload['customer_id'] = customer2.id
    resp = client.post('/api/orders/', payload, format='json')
    assert resp.status_code == 201
    from apps.orders.models import Order
    o = Order.objects.get(pk=resp.data['id'])
    assert o.customer_id == customer.id
    assert o.customer_id != customer2.id


def test_available_orders_for_master_filtered_by_radius_and_category(
    auth_client, master, master_far, order_published,
):
    """Master in range and matching category sees the order."""
    client = auth_client(master)
    resp = client.get('/api/orders/available/')
    assert resp.status_code == 200
    ids = [o['id'] for o in resp.data['results']]
    assert order_published.id in ids


def test_available_orders_excludes_master_out_of_radius(auth_client, master_far, order_published):
    client = auth_client(master_far)
    resp = client.get('/api/orders/available/')
    assert resp.status_code == 200
    ids = [o['id'] for o in resp.data['results']]
    assert order_published.id not in ids


def test_atomic_double_take_prevented(db, master, order_published):
    """Calling take_order twice for the same order must fail the second call."""
    from apps.orders.services import take_order
    from apps.common.exceptions import DomainError

    o1 = take_order(order_published.id, master)
    assert o1.master_id == master.id

    with pytest.raises(DomainError):
        take_order(order_published.id, master)


def test_start_work_only_by_assigned_master(auth_client, customer, order_assigned):
    """A non-assigned user cannot start work."""
    client = auth_client(customer)
    resp = client.post(f'/api/orders/{order_assigned.id}/start/')
    assert resp.status_code in (400, 403)


def test_start_work_by_assigned_master(auth_client, master, order_assigned):
    client = auth_client(master)
    resp = client.post(f'/api/orders/{order_assigned.id}/start/')
    assert resp.status_code == 200
    order_assigned.refresh_from_db()
    assert order_assigned.status == 'in_progress'


def test_mark_done_sets_can_confirm_after(auth_client, master, order_assigned):
    from django.utils import timezone
    from datetime import timedelta

    client = auth_client(master)
    client.post(f'/api/orders/{order_assigned.id}/start/')
    resp = client.post(f'/api/orders/{order_assigned.id}/mark-done/')
    assert resp.status_code == 200
    order_assigned.refresh_from_db()
    assert order_assigned.status == 'work_marked_done'
    assert order_assigned.done_marked_at is not None
    assert order_assigned.can_confirm_after > timezone.now() + timedelta(minutes=50)


def test_confirm_blocked_before_can_confirm_after(auth_client, customer, master, order_assigned):
    client_m = auth_client(master)
    client_m.post(f'/api/orders/{order_assigned.id}/start/')
    client_m.post(f'/api/orders/{order_assigned.id}/mark-done/')

    client_c = auth_client(customer)
    resp = client_c.post(f'/api/orders/{order_assigned.id}/confirm/')
    assert resp.status_code == 400
    assert 'cooldown' in str(resp.data).lower() or 'confirm' in str(resp.data).lower()


def test_confirm_after_cooldown_succeeds(auth_client, customer, master, order_assigned):
    from django.utils import timezone
    from datetime import timedelta
    from apps.orders.models import Order

    client_m = auth_client(master)
    client_m.post(f'/api/orders/{order_assigned.id}/start/')
    client_m.post(f'/api/orders/{order_assigned.id}/mark-done/')

    # Fast-forward
    Order.objects.filter(pk=order_assigned.id).update(
        can_confirm_after=timezone.now() - timedelta(minutes=1),
    )
    client_c = auth_client(customer)
    resp = client_c.post(f'/api/orders/{order_assigned.id}/confirm/')
    assert resp.status_code == 200, resp.content
    order_assigned.refresh_from_db()
    assert order_assigned.status == 'confirmed'
