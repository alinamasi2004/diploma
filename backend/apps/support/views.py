from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import DomainError
from apps.common.permissions import IsSupport

from . import services
from .models import EmergencyIncident, SupportActionLog
from .serializers import EmergencyIncidentSerializer, SupportActionLogSerializer


class EmergencyIncidentViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = EmergencyIncidentSerializer
    permission_classes = [IsSupport]
    queryset = EmergencyIncident.objects.all()
    filterset_fields = ['status', 'priority']

    @action(detail=True, methods=['post'])
    def take(self, request, pk=None):
        try:
            incident = services.take_incident(incident_id=int(pk), operator=request.user)
        except DomainError as e:
            return Response({'error': {'code': e.default_code, 'message': str(e.detail)}}, status=e.status_code)
        return Response(EmergencyIncidentSerializer(incident).data)

    @action(detail=True, methods=['post'])
    def resolve(self, request, pk=None):
        try:
            incident = services.resolve_incident(
                incident_id=int(pk),
                operator=request.user,
                action_type=request.data.get('action_type'),
                comment=request.data.get('comment', ''),
                refund_split=request.data.get('refund_split'),
            )
        except DomainError as e:
            return Response({'error': {'code': e.default_code, 'message': str(e.detail)}}, status=e.status_code)
        return Response(EmergencyIncidentSerializer(incident).data)


class SupportActionLogListView(APIView):
    permission_classes = [IsSupport]

    def get(self, request):
        qs = SupportActionLog.objects.all().order_by('-created_at')
        # Optional filters
        action_type = request.query_params.get('action_type')
        if action_type:
            qs = qs.filter(action_type=action_type)
        order_id = request.query_params.get('order_id')
        if order_id:
            qs = qs.filter(order_id=order_id)
        # Simple cap for the MVP
        qs = qs[:500]
        return Response(SupportActionLogSerializer(qs, many=True).data)


class SupportBlockUserView(APIView):
    permission_classes = [IsSupport]

    def post(self, request):
        user_id = request.data.get('user_id')
        if not user_id:
            return Response({'error': {'message': 'user_id required'}}, status=status.HTTP_400_BAD_REQUEST)
        try:
            log = services.support_block_user(
                operator=request.user,
                user_id=int(user_id),
                comment=request.data.get('comment', ''),
            )
        except DomainError as e:
            return Response({'error': {'code': e.default_code, 'message': str(e.detail)}}, status=e.status_code)
        return Response(SupportActionLogSerializer(log).data)
