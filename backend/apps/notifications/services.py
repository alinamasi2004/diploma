"""notify_user is intentionally simple and safe to call from anywhere.

It MUST NOT raise on transport failures (e.g., Redis down) — notifications
are a best-effort side channel and shouldn't break domain transactions.
"""
import logging
from typing import Optional

from django.conf import settings

from apps.users.models import User, UserRole

from .models import Notification

logger = logging.getLogger('homeservice.notifications')


def notify_user(user: User, *, type_: str, title: str, body: str = '', payload: Optional[dict] = None) -> Notification:
    """Persist a notification and push it over WebSocket if Channels is configured."""
    notification = Notification.objects.create(
        user=user,
        type=type_,
        title=title,
        body=body,
        payload=payload or {},
    )
    try:
        _broadcast(user.id, notification)
    except Exception as exc:  # noqa: BLE001
        # Notifications are best-effort — never break a domain transaction.
        logger.warning('Notification broadcast failed: %s', exc)
    return notification


def notify_support_role(*, type_: str, title: str, body: str = '', payload: Optional[dict] = None) -> int:
    """Fan out a notification to every active support user."""
    support_users = User.objects.filter(role=UserRole.SUPPORT, is_active=True, is_blocked=False)
    created = 0
    for u in support_users:
        notify_user(u, type_=type_, title=title, body=body, payload=payload)
        created += 1
    return created


def _broadcast(user_id: int, notification: Notification) -> None:
    """Best-effort WebSocket push. Never raises."""
    try:
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync

        layer = get_channel_layer()
        if not layer:
            return
        async_to_sync(layer.group_send)(
            f'notifications.user.{user_id}',
            {
                'type': 'notification.message',
                'data': {
                    'id': notification.id,
                    'type': notification.type,
                    'title': notification.title,
                    'body': notification.body,
                    'payload': notification.payload,
                    'created_at': notification.created_at.isoformat(),
                },
            },
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning('Notification broadcast skipped: %s', exc)
