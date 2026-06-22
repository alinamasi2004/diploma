from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from apps.common.permissions import IsAuthenticatedAndActive
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.orders.models import Order

from .models import ChatRoom, Message
from .serializers import ChatRoomSerializer, MessageSerializer
from .services import ensure_chat_room


def _get_room_for_user(room_id: int, user) -> ChatRoom:
    try:
        room = ChatRoom.objects.select_related('order').get(pk=room_id)
    except ChatRoom.DoesNotExist as exc:
        raise NotFound('Room not found.') from exc
    if not room.is_participant(user):
        raise PermissionDenied('You are not a participant of this chat.')
    return room


class OrderChatView(APIView):
    """Get or create the chat room for an order."""
    permission_classes = [IsAuthenticatedAndActive]

    def get(self, request, order_id: int):
        try:
            order = Order.objects.get(pk=order_id)
        except Order.DoesNotExist:
            raise NotFound('Order not found.')
        if request.user.id not in (order.customer_id, order.master_id) and not request.user.is_support:
            raise PermissionDenied('Not your order.')
        room = ensure_chat_room(order)
        if not room:
            return Response({'detail': 'Chat is available after master assignment.'}, status=status.HTTP_409_CONFLICT)
        return Response(ChatRoomSerializer(room).data)


class RoomMessagesView(APIView):
    permission_classes = [IsAuthenticatedAndActive]

    def get(self, request, room_id: int):
        room = _get_room_for_user(room_id, request.user)
        messages = room.messages.all()
        return Response(MessageSerializer(messages, many=True).data)

    def post(self, request, room_id: int):
        room = _get_room_for_user(room_id, request.user)
        serializer = MessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        msg = Message.objects.create(
            room=room,
            sender=request.user,
            text=serializer.validated_data['text'],
            attachments=serializer.validated_data.get('attachments', []),
        )
        _broadcast_message(room, msg)
        return Response(MessageSerializer(msg).data, status=status.HTTP_201_CREATED)


def _broadcast_message(room: ChatRoom, msg: Message) -> None:
    try:
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync
        layer = get_channel_layer()
        if not layer:
            return
        async_to_sync(layer.group_send)(
            f'chat.order.{room.order_id}',
            {
                'type': 'chat.message',
                'data': MessageSerializer(msg).data,
            },
        )
    except Exception:
        pass
