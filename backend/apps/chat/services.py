"""Chat domain services."""
from typing import Optional

from .models import ChatRoom


def ensure_chat_room(order) -> Optional[ChatRoom]:
    """Idempotently create a chat room for an assigned order.

    Returns None if the order doesn't have a master yet.
    """
    if not order.master_id:
        return None
    room, _ = ChatRoom.objects.get_or_create(
        order=order,
        defaults={
            'customer': order.customer,
            'master': order.master,
        },
    )
    return room
