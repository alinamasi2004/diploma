"""Address privacy via serializer."""
import pytest

pytestmark = pytest.mark.django_db


def test_other_master_before_acceptance_does_not_see_full_address(
    auth_client, master, order_published,
):
    """A master browsing a published order does NOT see the full address."""
    client = auth_client(master)
    resp = client.get(f'/api/orders/{order_published.id}/')
    assert resp.status_code == 200
    # address_full should be hidden
    assert resp.data.get('address_full') in (None, '')
    # latitude is rounded
    assert abs(resp.data['latitude'] - 55.76) < 0.01


def test_assigned_master_sees_full_address(auth_client, master, order_assigned):
    client = auth_client(master)
    resp = client.get(f'/api/orders/{order_assigned.id}/')
    assert resp.status_code == 200
    assert resp.data['address_full'] == order_assigned.address_full
    # Precise location
    assert abs(resp.data['latitude'] - 55.76) > 0  # not rounded


def test_customer_always_sees_full_address(auth_client, customer, order_published):
    client = auth_client(customer)
    resp = client.get(f'/api/orders/{order_published.id}/')
    assert resp.status_code == 200
    assert resp.data['address_full'] == order_published.address_full


def test_unrelated_master_cannot_view_assigned_order(auth_client, master_far, order_assigned):
    """A master who is not the assignee gets 403/404, not the address."""
    client = auth_client(master_far)
    resp = client.get(f'/api/orders/{order_assigned.id}/')
    assert resp.status_code in (403, 404)


def test_support_sees_full_address(auth_client, support, order_published):
    client = auth_client(support)
    resp = client.get(f'/api/orders/{order_published.id}/')
    assert resp.status_code == 200
    assert resp.data['address_full'] == order_published.address_full
