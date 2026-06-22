from rest_framework import serializers

from .models import ChatRoom, Message


class MessageSerializer(serializers.ModelSerializer):
    sender_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = Message
        fields = ('id', 'room_id', 'sender_id', 'text', 'attachments', 'is_read', 'created_at')
        read_only_fields = ('id', 'room_id', 'sender_id', 'is_read', 'created_at')

    def validate_text(self, value: str) -> str:
        v = (value or '').strip()
        if not v:
            raise serializers.ValidationError('Empty message.')
        if len(v) > 4000:
            raise serializers.ValidationError('Message too long.')
        return v


class ChatRoomSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatRoom
        fields = ('id', 'order_id', 'customer_id', 'master_id', 'created_at')
        read_only_fields = fields
