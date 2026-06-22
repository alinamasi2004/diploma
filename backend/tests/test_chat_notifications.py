"""Chat room creation, access control, and notification side-channel safety."""
import pytest

pytestmark = pytest.mark.django_db


def test_chat_room_created_when_master_takes_order(db, master, order_published):
    from apps.orders.services import take_order
    from apps.chat.models import ChatRoom

    take_order(order_published.id, master)
    assert ChatRoom.objects.filter(order=order_published).exists()


def test_chat_room_access_for_participants(auth_client, customer, master, order_assigned):
    from apps.chat.services import ensure_chat_room
    room = ensure_chat_room(order_assigned)
    assert room is not None

    # Customer can read & post
    client_c = auth_client(customer)
    r = client_c.get(f'/api/chat/rooms/{room.id}/messages/')
    assert r.status_code == 200
    r = client_c.post(f'/api/chat/rooms/{room.id}/messages/', {'text': 'Hello'}, format='json')
    assert r.status_code == 201

    # Master can read it too
    client_m = auth_client(master)
    r = client_m.get(f'/api/chat/rooms/{room.id}/messages/')
    assert r.status_code == 200
    assert any(m['text'] == 'Hello' for m in r.data)


def test_chat_room_blocked_for_outsider(auth_client, master_far, order_assigned):
    from apps.chat.services import ensure_chat_room
    room = ensure_chat_room(order_assigned)

    client = auth_client(master_far)
    r = client.get(f'/api/chat/rooms/{room.id}/messages/')
    assert r.status_code == 403


def test_support_has_chat_access(auth_client, support, order_assigned):
    from apps.chat.services import ensure_chat_room
    room = ensure_chat_room(order_assigned)
    client = auth_client(support)
    r = client.get(f'/api/chat/rooms/{room.id}/messages/')
    assert r.status_code == 200


def test_notify_user_does_not_break_when_channels_down(db, customer):
    """notify_user must persist the Notification even if Channels broadcast fails."""
    from apps.notifications import services as notif_services
    from apps.notifications.models import Notification

    original = notif_services._broadcast

    def boom(*args, **kwargs):
        raise RuntimeError('channels down')

    notif_services._broadcast = boom
    try:
        n = notif_services.notify_user(customer, type_='test', title='hello', body='world')
        assert Notification.objects.filter(pk=n.pk).exists()
    finally:
        notif_services._broadcast = original
