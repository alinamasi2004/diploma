"""Dispute open / judge selection / majority vote."""
import pytest

pytestmark = pytest.mark.django_db


def test_open_dispute_by_customer(auth_client, customer, master, order_assigned, judges):
    client = auth_client(customer)
    resp = client.post(
        f'/api/orders/{order_assigned.id}/open-dispute/',
        {'reason': 'Bad work', 'comment': 'See attached photo'}, format='json',
    )
    assert resp.status_code == 201, resp.content
    order_assigned.refresh_from_db()
    assert order_assigned.status == 'dispute_opened'

    # 3 judges assigned
    from apps.disputes.models import Dispute, DisputeJudge
    dispute = Dispute.objects.get(order=order_assigned)
    assert DisputeJudge.objects.filter(dispute=dispute).count() == 3


def test_non_participant_cannot_open_dispute(auth_client, customer2, order_assigned, judges):
    client = auth_client(customer2)
    resp = client.post(
        f'/api/orders/{order_assigned.id}/open-dispute/',
        {'reason': 'meddling'}, format='json',
    )
    assert resp.status_code in (400, 403, 404)


def test_only_judge_can_vote(auth_client, customer, master, order_assigned, judges, master_far):
    client_c = auth_client(customer)
    resp = client_c.post(f'/api/orders/{order_assigned.id}/open-dispute/', {'reason': 'X'}, format='json')
    assert resp.status_code == 201
    dispute_id = resp.data['id']

    # Random master who isn't a judge tries to vote.
    client_x = auth_client(master_far)
    resp = client_x.post(f'/api/disputes/{dispute_id}/vote/', {'vote': 'pay_master'}, format='json')
    assert resp.status_code == 400


def test_majority_resolves_dispute_to_pay_master(auth_client, customer, order_assigned, judges):
    """2 of 3 vote pay_master → order goes to resolved_paid, payment captured."""
    from apps.orders.models import Order
    from apps.payments.models import Payment, PaymentStatus

    client_c = auth_client(customer)
    resp = client_c.post(f'/api/orders/{order_assigned.id}/open-dispute/', {'reason': 'X'}, format='json')
    assert resp.status_code == 201
    dispute_id = resp.data['id']

    for j in judges[:2]:
        client_j = auth_client(j)
        r = client_j.post(f'/api/disputes/{dispute_id}/vote/', {'vote': 'pay_master'}, format='json')
        assert r.status_code == 200

    order_assigned.refresh_from_db()
    assert order_assigned.status == 'resolved_paid'

    p = Payment.objects.get(order_id=order_assigned.id)
    assert p.status == PaymentStatus.CAPTURED


def test_majority_resolves_full_refund(auth_client, customer, order_assigned, judges):
    from apps.payments.models import Payment, PaymentStatus

    client_c = auth_client(customer)
    resp = client_c.post(f'/api/orders/{order_assigned.id}/open-dispute/', {'reason': 'X'}, format='json')
    dispute_id = resp.data['id']

    for j in judges[:2]:
        client_j = auth_client(j)
        client_j.post(f'/api/disputes/{dispute_id}/vote/', {'vote': 'full_refund'}, format='json')

    order_assigned.refresh_from_db()
    assert order_assigned.status == 'resolved_refund'

    p = Payment.objects.get(order_id=order_assigned.id)
    assert p.status == PaymentStatus.REFUNDED


def test_judge_cannot_vote_twice(auth_client, customer, order_assigned, judges):
    client_c = auth_client(customer)
    resp = client_c.post(f'/api/orders/{order_assigned.id}/open-dispute/', {'reason': 'X'}, format='json')
    dispute_id = resp.data['id']

    client_j = auth_client(judges[0])
    r1 = client_j.post(f'/api/disputes/{dispute_id}/vote/', {'vote': 'pay_master'}, format='json')
    assert r1.status_code == 200
    r2 = client_j.post(f'/api/disputes/{dispute_id}/vote/', {'vote': 'full_refund'}, format='json')
    assert r2.status_code == 400
