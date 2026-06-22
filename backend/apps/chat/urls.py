from django.urls import path

from .views import OrderChatView, RoomMessagesView

urlpatterns = [
    path('orders/<int:order_id>/chat/', OrderChatView.as_view(), name='order-chat'),
    path('chat/rooms/<int:room_id>/messages/', RoomMessagesView.as_view(), name='room-messages'),
]
