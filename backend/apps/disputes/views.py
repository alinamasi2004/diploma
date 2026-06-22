from rest_framework import status, viewsets
from rest_framework.decorators import action
from apps.common.permissions import IsAuthenticatedAndActive
from rest_framework.response import Response

from apps.common.exceptions import DomainError
from apps.users.models import UserRole

from . import services
from .models import Dispute, DisputeJudge
from .serializers import DisputeSerializer


class DisputeViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = DisputeSerializer
    permission_classes = [IsAuthenticatedAndActive]
    queryset = Dispute.objects.select_related('order').prefetch_related('judges').all()

    def get_queryset(self):
        u = self.request.user
        if u.is_support:
            return self.queryset
        # Participants
        qs = self.queryset.filter(
            order__customer=u
        ) | self.queryset.filter(order__master=u)
        # Judges
        if u.role == UserRole.MASTER:
            qs = qs | self.queryset.filter(judges__master=u)
        return qs.distinct()

    @action(detail=True, methods=['post'])
    def vote(self, request, pk=None):
        try:
            dispute = services.cast_vote(
                dispute_id=int(pk),
                voter=request.user,
                vote=request.data.get('vote'),
                comment=request.data.get('comment', ''),
            )
        except DomainError as e:
            return Response({'error': {'code': e.default_code, 'message': str(e.detail)}}, status=e.status_code)
        except Dispute.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)
        return Response(DisputeSerializer(dispute).data)
