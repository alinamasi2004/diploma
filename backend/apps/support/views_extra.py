"""Доп. views для поддержки, не связанные с инцидентами напрямую."""
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import DomainError
from apps.common.permissions import IsSupport
from apps.disputes.services import support_resolve_dispute
from apps.disputes.serializers import DisputeSerializer


class SupportDisputeResolveView(APIView):
    """POST /api/support/disputes/<id>/resolve/

    Body: { "resolution": "pay_master|partial_refund|full_refund", "comment": "..." }
    """
    permission_classes = [IsSupport]

    def post(self, request, id: int):
        try:
            dispute = support_resolve_dispute(
                dispute_id=int(id),
                operator=request.user,
                resolution=request.data.get('resolution'),
                comment=request.data.get('comment', ''),
            )
        except DomainError as e:
            return Response(
                {'error': {'code': e.default_code, 'message': str(e.detail)}},
                status=e.status_code,
            )
        return Response(DisputeSerializer(dispute).data)
