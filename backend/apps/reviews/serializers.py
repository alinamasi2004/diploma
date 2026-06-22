from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import DomainError
from apps.orders.models import Order

from .models import Review
from .services import submit_review


class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = (
            'id', 'order_id', 'author_id', 'target_id', 'rating', 'comment',
            'is_published', 'created_at', 'published_at',
        )
        read_only_fields = ('id', 'author_id', 'target_id', 'is_published', 'created_at', 'published_at')


class OrderReviewView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, order_id: int):
        try:
            order = Order.objects.get(pk=order_id)
        except Order.DoesNotExist:
            raise NotFound('Order not found.')
        try:
            review = submit_review(
                order=order,
                author=request.user,
                rating=request.data.get('rating'),
                comment=request.data.get('comment', ''),
            )
        except DomainError as e:
            return Response({'error': {'code': e.default_code, 'message': str(e.detail)}}, status=e.status_code)
        except Exception as e:  # validation issues
            return Response({'error': {'code': 'invalid', 'message': str(e)}}, status=status.HTTP_400_BAD_REQUEST)
        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)

    def get(self, request, order_id: int):
        """Return reviews of this order visible to the requester."""
        try:
            order = Order.objects.get(pk=order_id)
        except Order.DoesNotExist:
            raise NotFound('Order not found.')

        qs = Review.objects.filter(order=order)
        u = request.user
        if u.id == order.customer_id or (order.master_id and u.id == order.master_id) or u.is_support:
            # Participants/support can always see their own reviews and any published reviews.
            visible = list(qs.filter(Q_author_or_published(u.id)))
        else:
            visible = list(qs.filter(is_published=True))
        return Response(ReviewSerializer(visible, many=True).data)


def Q_author_or_published(user_id: int):
    from django.db.models import Q
    return Q(is_published=True) | Q(author_id=user_id)


class UserReviewsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, user_id: int):
        qs = Review.objects.filter(target_id=user_id, is_published=True).order_by('-published_at')
        return Response(ReviewSerializer(qs, many=True).data)
