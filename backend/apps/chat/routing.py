from django.urls import re_path

from .consumers import ChatConsumer, NotificationsConsumer

websocket_urlpatterns = [
    re_path(r'^ws/orders/(?P<order_id>\d+)/chat/$', ChatConsumer.as_asgi()),
    re_path(r'^ws/notifications/$', NotificationsConsumer.as_asgi()),
]
