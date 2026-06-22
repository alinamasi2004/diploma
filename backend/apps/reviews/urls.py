from django.urls import path

from .serializers import OrderReviewView, UserReviewsView

urlpatterns = [
    path('orders/<int:order_id>/reviews/', OrderReviewView.as_view(), name='order-reviews'),
    path('users/<int:user_id>/reviews/', UserReviewsView.as_view(), name='user-reviews'),
]
