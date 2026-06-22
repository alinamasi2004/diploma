"""OTP/JWT auth tests."""
import pytest

pytestmark = pytest.mark.django_db


def test_request_otp_creates_code(api_client):
    resp = api_client.post('/api/auth/request-otp/', {'phone': '+70000005000'}, format='json')
    assert resp.status_code == 200
    from apps.users.models import OTPCode
    assert OTPCode.objects.filter(phone='+70000005000', is_used=False).exists()


def test_request_otp_validates_phone_format(api_client):
    resp = api_client.post('/api/auth/request-otp/', {'phone': '12345'}, format='json')
    assert resp.status_code == 400


def test_verify_otp_creates_user_and_returns_jwt(api_client):
    api_client.post('/api/auth/request-otp/', {'phone': '+70000005001'}, format='json')
    from apps.users.models import OTPCode
    otp = OTPCode.objects.filter(phone='+70000005001', is_used=False).latest('created_at')
    resp = api_client.post(
        '/api/auth/verify-otp/',
        {'phone': '+70000005001', 'code': otp.code, 'role': 'customer'},
        format='json',
    )
    assert resp.status_code == 200, resp.content
    assert 'access' in resp.data
    assert 'refresh' in resp.data
    assert resp.data['user']['role'] == 'customer'
    assert resp.data['is_new_user'] is True


def test_verify_otp_wrong_code_fails(api_client):
    api_client.post('/api/auth/request-otp/', {'phone': '+70000005002'}, format='json')
    resp = api_client.post(
        '/api/auth/verify-otp/',
        {'phone': '+70000005002', 'code': '9999', 'role': 'customer'},
        format='json',
    )
    assert resp.status_code == 400


def test_me_requires_auth(api_client):
    resp = api_client.get('/api/auth/me/')
    assert resp.status_code == 401


def test_me_returns_user(auth_client, customer):
    client = auth_client(customer)
    resp = client.get('/api/auth/me/')
    assert resp.status_code == 200
    assert resp.data['phone'] == customer.phone
    assert resp.data['role'] == 'customer'
