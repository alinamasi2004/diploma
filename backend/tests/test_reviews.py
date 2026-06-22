"""Two-sided hidden reviews."""
import pytest

pytestmark = pytest.mark.django_db


@pytest.fixture
def completed_order(db, customer, master, order_assigned):
    """Bring the order all the way to 'confirmed'."""
    from apps.orders.models import Order, OrderStatus
    from django.utils import timezone
    from datetime import timedelta

    Order.objects.filter(pk=order_assigned.id).update(
        status=OrderStatus.CONFIRMED,
        started_at=timezone.now() - timedelta(hours=2),
        done_marked_at=timezone.now() - timedelta(hours=1),
        completed_at=timezone.now(),
    )
    return Order.objects.get(pk=order_assigned.id)


def test_review_hidden_until_other_side_reviews(auth_client, customer, master, completed_order):
    client_c = auth_client(customer)
    r = client_c.post(
        f'/api/orders/{completed_order.id}/reviews/',
        {'rating': 5, 'comment': 'Great work'}, format='json',
    )
    assert r.status_code == 201, r.content

    # Master cannot see customer's review until they review back.
    client_m = auth_client(master)
    r = client_m.get(f'/api/orders/{completed_order.id}/reviews/')
    assert r.status_code == 200
    visible = r.data
    # Review by customer is not yet published; for the master it shouldn't appear.
    assert all(rv['is_published'] is False or rv['author_id'] == master.id for rv in visible)


def test_review_published_after_both_sides(auth_client, customer, master, completed_order):
    client_c = auth_client(customer)
    r = client_c.post(
        f'/api/orders/{completed_order.id}/reviews/',
        {'rating': 5, 'comment': 'A+'}, format='json',
    )
    assert r.status_code == 201

    client_m = auth_client(master)
    r = client_m.post(
        f'/api/orders/{completed_order.id}/reviews/',
        {'rating': 4, 'comment': 'OK'}, format='json',
    )
    assert r.status_code == 201

    from apps.reviews.models import Review
    revs = list(Review.objects.filter(order=completed_order))
    assert len(revs) == 2
    assert all(rv.is_published for rv in revs)


def test_rating_recomputed_after_publication(auth_client, customer, master, completed_order):
    client_c = auth_client(customer)
    client_c.post(
        f'/api/orders/{completed_order.id}/reviews/',
        {'rating': 5, 'comment': 'A+'}, format='json',
    )
    client_m = auth_client(master)
    client_m.post(
        f'/api/orders/{completed_order.id}/reviews/',
        {'rating': 4, 'comment': 'OK'}, format='json',
    )

    master.refresh_from_db()
    profile = master.profile
    profile.refresh_from_db()
    assert profile.reviews_count == 1
    # Customer gave master a 5
    assert float(profile.rating) == pytest.approx(5.0)


def test_cannot_review_twice(auth_client, customer, completed_order):
    client = auth_client(customer)
    r1 = client.post(
        f'/api/orders/{completed_order.id}/reviews/',
        {'rating': 5}, format='json',
    )
    assert r1.status_code == 201
    r2 = client.post(
        f'/api/orders/{completed_order.id}/reviews/',
        {'rating': 4}, format='json',
    )
    assert r2.status_code == 400
