"""Emergency incidents and audited support actions."""
import pytest
from django.utils import timezone
from datetime import timedelta

pytestmark = pytest.mark.django_db


def test_create_emergency_flags_order(auth_client, customer, master, order_assigned):
    client = auth_client(customer)
    resp = client.post(
        f'/api/orders/{order_assigned.id}/emergency/',
        {'reason': 'Master is being aggressive', 'priority': 'critical'},
        format='json',
    )
    assert resp.status_code == 201, resp.content
    order_assigned.refresh_from_db()
    assert order_assigned.status == 'emergency_flagged'

    from apps.support.models import EmergencyIncident
    assert EmergencyIncident.objects.filter(order=order_assigned, status='open').exists()


def test_emergency_blocks_normal_confirmation(auth_client, customer, master, order_assigned):
    """Even after cooldown elapses, confirm should fail when emergency is active."""
    client_m = auth_client(master)
    client_m.post(f'/api/orders/{order_assigned.id}/start/')
    client_m.post(f'/api/orders/{order_assigned.id}/mark-done/')

    # Customer raises emergency
    client_c = auth_client(customer)
    client_c.post(f'/api/orders/{order_assigned.id}/emergency/', {'reason': 'X'}, format='json')

    # Even if cooldown is in the past, confirm must be blocked
    from apps.orders.models import Order
    Order.objects.filter(pk=order_assigned.id).update(can_confirm_after=timezone.now() - timedelta(minutes=1))

    resp = client_c.post(f'/api/orders/{order_assigned.id}/confirm/')
    assert resp.status_code == 400


def test_only_participants_can_create_emergency(auth_client, customer2, order_assigned):
    client = auth_client(customer2)
    resp = client.post(
        f'/api/orders/{order_assigned.id}/emergency/',
        {'reason': 'random'}, format='json',
    )
    assert resp.status_code in (400, 403, 404)


def test_support_resolve_writes_action_log_for_full_refund(
    auth_client, customer, master, support, order_assigned,
):
    """Every support action must produce a SupportActionLog row."""
    # Trigger emergency
    client_c = auth_client(customer)
    r = client_c.post(f'/api/orders/{order_assigned.id}/emergency/', {'reason': 'X'}, format='json')
    incident_id = r.data['id']

    # Support takes it
    client_s = auth_client(support)
    r = client_s.post(f'/api/support/incidents/{incident_id}/take/')
    assert r.status_code == 200

    # Support resolves with full_refund
    r = client_s.post(
        f'/api/support/incidents/{incident_id}/resolve/',
        {'action_type': 'full_refund', 'comment': 'Customer protected'},
        format='json',
    )
    assert r.status_code == 200, r.content

    from apps.support.models import SupportActionLog
    log = SupportActionLog.objects.filter(
        support_operator=support, action_type='full_refund', order=order_assigned,
    ).first()
    assert log is not None
    assert log.previous_status == 'emergency_flagged'
    assert log.new_status == 'resolved_refund'

    from apps.payments.models import Payment, PaymentStatus
    p = Payment.objects.get(order_id=order_assigned.id)
    assert p.status == PaymentStatus.REFUNDED


def test_support_pay_master_writes_log(auth_client, customer, support, order_assigned):
    client_c = auth_client(customer)
    r = client_c.post(f'/api/orders/{order_assigned.id}/emergency/', {'reason': 'X'}, format='json')
    incident_id = r.data['id']

    client_s = auth_client(support)
    client_s.post(f'/api/support/incidents/{incident_id}/take/')
    r = client_s.post(
        f'/api/support/incidents/{incident_id}/resolve/',
        {'action_type': 'pay_master', 'comment': 'Master was right'},
        format='json',
    )
    assert r.status_code == 200, r.content

    from apps.support.models import SupportActionLog
    assert SupportActionLog.objects.filter(
        support_operator=support, action_type='pay_master', order=order_assigned,
    ).exists()


def test_non_support_cannot_resolve_incident(auth_client, customer, master, order_assigned):
    client_c = auth_client(customer)
    r = client_c.post(f'/api/orders/{order_assigned.id}/emergency/', {'reason': 'X'}, format='json')
    incident_id = r.data['id']

    # Customer tries to take/resolve
    r = client_c.post(f'/api/support/incidents/{incident_id}/take/')
    assert r.status_code == 403


def test_support_block_customer_writes_log(auth_client, support, customer):
    client = auth_client(support)
    r = client.post(
        '/api/support/block-user/',
        {'user_id': customer.id, 'comment': 'fraud'}, format='json',
    )
    assert r.status_code == 200, r.content

    customer.refresh_from_db()
    assert customer.is_blocked is True

    from apps.support.models import SupportActionLog
    assert SupportActionLog.objects.filter(
        support_operator=support, action_type='block_customer',
    ).exists()
