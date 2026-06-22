"""Shared pytest fixtures for HomeService backend.

Tests assume a PostGIS-enabled Postgres database. Use:
    docker compose -f docker-compose.test.yml up -d  # or use the main compose
    make test
"""
from decimal import Decimal

import pytest
from django.contrib.gis.geos import Point
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken


# ---------- core fixtures ----------

@pytest.fixture
def api_client():
    return APIClient()


def _auth(client: APIClient, user) -> APIClient:
    token = str(RefreshToken.for_user(user).access_token)
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
    return client


@pytest.fixture
def auth_client(api_client):
    def make(user):
        return _auth(api_client, user)
    return make


# ---------- users ----------

@pytest.fixture
def customer(db):
    from apps.users.models import User, UserRole
    from apps.profiles.models import Profile
    user = User.objects.create_user(phone='+70000001001', role=UserRole.CUSTOMER, is_phone_verified=True)
    Profile.objects.get_or_create(user=user, defaults={'first_name': 'C1'})
    return user


@pytest.fixture
def customer2(db):
    from apps.users.models import User, UserRole
    from apps.profiles.models import Profile
    user = User.objects.create_user(phone='+70000001002', role=UserRole.CUSTOMER, is_phone_verified=True)
    Profile.objects.get_or_create(user=user)
    return user


@pytest.fixture
def support(db):
    from apps.users.models import User, UserRole
    from apps.profiles.models import Profile
    user = User.objects.create_user(phone='+70000003001', role=UserRole.SUPPORT, is_phone_verified=True)
    Profile.objects.get_or_create(user=user)
    return user


@pytest.fixture
def categories(db):
    from apps.categories.models import ServiceCategory
    data = [
        ('Cleaning', 'cleaning'),
        ('Plumbing', 'plumbing'),
        ('Electrics', 'electrics'),
    ]
    return {slug: ServiceCategory.objects.create(name=name, slug=slug, is_active=True)
            for name, slug in data}


def _make_master(phone: str, *, base, radius_km=20, cats=None, verified=True, completed=3):
    from apps.users.models import User, UserRole
    from apps.profiles.models import Profile, MasterProfile
    user = User.objects.create_user(phone=phone, role=UserRole.MASTER, is_phone_verified=True)
    Profile.objects.get_or_create(user=user)
    mp = MasterProfile.objects.create(
        user=user,
        base_location=base,
        base_address='Moscow',
        work_radius_km=radius_km,
        is_verified=verified,
        is_available=True,
        completed_orders_count=completed,
    )
    if cats:
        mp.categories.set(cats)
    return user


@pytest.fixture
def moscow_point():
    return Point(37.6173, 55.7558, srid=4326)


@pytest.fixture
def nearby_point():
    return Point(37.6200, 55.7600, srid=4326)


@pytest.fixture
def far_point():
    return Point(50.0, 60.0, srid=4326)


@pytest.fixture
def master(db, categories, moscow_point):
    return _make_master(
        '+70000002001',
        base=moscow_point,
        cats=[categories['cleaning'], categories['plumbing']],
    )


@pytest.fixture
def master_far(db, categories, far_point):
    return _make_master(
        '+70000002002',
        base=far_point,
        radius_km=5,
        cats=[categories['cleaning']],
    )


@pytest.fixture
def judges(db, categories, moscow_point):
    return [
        _make_master(f'+7000002009{i}', base=moscow_point, cats=[categories['cleaning']], verified=True, completed=5)
        for i in range(3)
    ]


# ---------- orders/payments ----------

@pytest.fixture
def order_published(db, customer, categories, nearby_point):
    """Order in PUBLISHED state with HELD payment, ready to be taken."""
    from apps.orders.models import Order, OrderStatus
    from apps.payments.models import Payment, PaymentStatus
    from django.utils import timezone
    order = Order.objects.create(
        customer=customer,
        category=categories['cleaning'],
        title='Cleaning',
        description='Clean my flat',
        address_full='Tverskaya 7, ap. 42',
        address_public_area='Tverskoy district',
        location=nearby_point,
        price=Decimal('3000.00'),
        status=OrderStatus.PUBLISHED,
    )
    Payment.objects.create(
        order=order, customer=customer, amount=order.price,
        status=PaymentStatus.HELD, held_at=timezone.now(),
    )
    return order


@pytest.fixture
def order_assigned(db, customer, master, categories, nearby_point):
    from apps.orders.models import Order, OrderStatus
    from apps.payments.models import Payment, PaymentStatus
    from django.utils import timezone
    order = Order.objects.create(
        customer=customer, master=master,
        category=categories['cleaning'],
        title='Cleaning', description='...',
        address_full='Arbat 12, ap. 5', address_public_area='Arbat',
        location=nearby_point,
        price=Decimal('3000.00'),
        status=OrderStatus.ASSIGNED,
        assigned_at=timezone.now(),
    )
    Payment.objects.create(
        order=order, customer=customer, amount=order.price,
        status=PaymentStatus.HELD, held_at=timezone.now(),
    )
    return order
