"""WebSocket consumer for order chat and personal notifications."""
import json
from typing import Optional

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .models import ChatRoom, Message


class ChatConsumer(AsyncJsonWebsocketConsumer):
    """Per-order chat. Group name: chat.order.<order_id>."""

    async def connect(self):
        user = self.scope.get('user')
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        if getattr(user, 'is_blocked', False):
            await self.close(code=4403)
            return
        self.order_id = int(self.scope['url_route']['kwargs']['order_id'])
        self.group = f'chat.order.{self.order_id}'

        room = await self._get_room()
        if not room:
            await self.close(code=4404)
            return
        if not await self._is_participant(room, user):
            await self.close(code=4403)
            return
        self.room_id = room.id
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if hasattr(self, 'group'):
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        text = (content.get('text') or '').strip()
        if not text or len(text) > 4000:
            return
        user = self.scope['user']
        msg = await self._save_message(self.room_id, user.id, text)
        await self.channel_layer.group_send(
            self.group,
            {'type': 'chat.message', 'data': msg},
        )

    async def chat_message(self, event):
        await self.send_json(event['data'])

    @database_sync_to_async
    def _get_room(self) -> Optional[ChatRoom]:
        try:
            return ChatRoom.objects.select_related('order').get(order_id=self.order_id)
        except ChatRoom.DoesNotExist:
            return None

    @database_sync_to_async
    def _is_participant(self, room: ChatRoom, user) -> bool:
        return room.is_participant(user)

    @database_sync_to_async
    def _save_message(self, room_id: int, sender_id: int, text: str) -> dict:
        msg = Message.objects.create(room_id=room_id, sender_id=sender_id, text=text)
        return {
            'id': msg.id,
            'room_id': msg.room_id,
            'sender_id': msg.sender_id,
            'text': msg.text,
            'attachments': msg.attachments,
            'is_read': msg.is_read,
            'created_at': msg.created_at.isoformat(),
        }


class NotificationsConsumer(AsyncJsonWebsocketConsumer):
    """Personal notifications stream. Group: notifications.user.<id>."""

    async def connect(self):
        user = self.scope.get('user')
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        if getattr(user, 'is_blocked', False):
            await self.close(code=4403)
            return
        self.group = f'notifications.user.{user.id}'
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if hasattr(self, 'group'):
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def notification_message(self, event):
        await self.send_json(event['data'])
