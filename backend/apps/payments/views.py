from rest_framework import status, viewsets
from rest_framework.decorators import action
from apps.common.permissions import IsAuthenticatedAndActive
from rest_framework.response import Response

from apps.common.permissions import IsSupport
from apps.users.models import UserRole

from . import services
from .models import Payment, Payout
from .serializers import PaymentSerializer, PayoutSerializer


class PaymentViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticatedAndActive]
    queryset = Payment.objects.select_related('order').all()

    def get_queryset(self):
        u = self.request.user
        if u.is_support:
            return self.queryset
        return self.queryset.filter(customer=u)

    @action(detail=True, methods=['post'])
    def refund(self, request, pk=None):
        """Support-initiated full refund."""
        if not request.user.is_support:
            return Response(status=status.HTTP_403_FORBIDDEN)
        payment = self.get_object()
        payment = services.refund_full(payment.order)
        return Response(PaymentSerializer(payment).data)
