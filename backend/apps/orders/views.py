from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.measure import D
from django.http import Http404
import logging
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.common.exceptions import DomainError
from apps.common.permissions import IsAuthenticatedAndActive
from apps.users.models import UserRole

from . import services
from .models import Order, OrderStatus
from .permissions import CanViewOrder
from .serializers import (
    OrderCreateSerializer,
    OrderReadSerializer,
    OrderListShortSerializer,
)

logger = logging.getLogger('homeservice.orders')


def _master_can_see_published(user, order: Order) -> bool:
    """Master видит published-заказ, только если он подходит по профилю/категории/радиусу."""
    if user.role != UserRole.MASTER:
        return False
    try:
        mp = user.master_profile
    except Exception:
        return False
    if not mp.is_configured() or not mp.is_available:
        return False
    if not mp.categories.filter(pk=order.category_id).exists():
        return False
    if not mp.base_location or not order.location:
        return False
    max_m = (mp.work_radius_km or 0) * 1000
    from apps.profiles.models import MasterProfile
    return MasterProfile.objects.filter(
        pk=mp.pk,
        base_location__distance_lte=(order.location, D(m=max_m)),
    ).exists()


class OrderViewSet(viewsets.GenericViewSet):
    queryset = Order.objects.select_related('category', 'customer', 'master').all()
    permission_classes = [IsAuthenticatedAndActive]

    def get_serializer_class(self):
        if self.action == 'create':
            return OrderCreateSerializer
        if self.action == 'list':
            return OrderListShortSerializer
        return OrderReadSerializer

    def get_queryset(self):
        user = self.request.user
        qs = self.queryset
        if user.is_support:
            return qs
        if user.role == UserRole.CUSTOMER:
            return qs.filter(customer=user)
        if user.role == UserRole.MASTER:
            return qs.filter(master=user)
        return qs.none()

    def get_object(self):
        from django.shortcuts import get_object_or_404
        obj = get_object_or_404(
            Order.objects.select_related('category', 'customer', 'master'),
            pk=self.kwargs['pk'],
        )
        user = self.request.user
        if obj.status == OrderStatus.PUBLISHED and user.role == UserRole.MASTER:
            if obj.master_id == user.id:
                return obj
            if _master_can_see_published(user, obj):
                return obj
            raise Http404()
        if user.role == UserRole.MASTER and obj.master_id == user.id:
            return obj
        permission = CanViewOrder()
        if not permission.has_object_permission(self.request, self, obj):
            self.permission_denied(self.request, message='Заказ недоступен.')
        return obj

    def list(self, request):
        page = self.paginate_queryset(self.get_queryset())
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)

    def retrieve(self, request, pk=None):
        order = self.get_object()
        return Response(OrderReadSerializer(order, context={'request': request}).data)

    def create(self, request):
        if request.user.role != UserRole.CUSTOMER:
            return Response(
                {'error': {'code': 'forbidden', 'message': 'Только заказчик может создавать заказы.'}},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.save()

        from apps.payments.services import create_pending_payment
        create_pending_payment(order)
        order = services.publish_order(order)

        return Response(
            OrderReadSerializer(order, context={'request': request}).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=['get'], url_path='available')
    def available(self, request):
        user = request.user
        if user.role != UserRole.MASTER:
            return Response({'results': []})
        try:
            mp = user.master_profile
        except Exception:
            return Response({'results': []})
        if not mp.is_configured():
            return Response({'results': []})

        cat_ids = list(mp.categories.values_list('id', flat=True))
        qs = (
            Order.objects
            .filter(status=OrderStatus.PUBLISHED, category_id__in=cat_ids, master__isnull=True)
            .annotate(distance=Distance('location', mp.base_location))
            .filter(location__dwithin=(mp.base_location, D(km=mp.work_radius_km)))
            .select_related('category', 'customer')
            .order_by('distance')
        )
        page = self.paginate_queryset(qs)
        serializer = OrderListShortSerializer(page, many=True, context={'request': request})
        return self.get_paginated_response(serializer.data)

    @action(detail=True, methods=['post'])
    def pay(self, request, pk=None):
        """Заказчик оплачивает заказ. Разрешено только после назначения мастера."""
        order = self.get_object()
        try:
            order = services.pay_order(order, request.user)
        except DomainError as e:
            return Response({'error': {'code': e.default_code, 'message': str(e.detail)}}, status=e.status_code)
        except Exception as e:
            logger.exception('Unexpected error in pay() for order %s', pk)
            return Response(
                {'error': {'code': 'payment_error', 'message': f'Не удалось провести оплату: {e}'}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        from apps.payments.serializers import PaymentSerializer
        from apps.payments.models import Payment
        payment = Payment.objects.filter(order=order).first()
        return Response({
            'payment': PaymentSerializer(payment).data if payment else None,
            'order': OrderReadSerializer(order, context={'request': request}).data,
        })

    @action(detail=True, methods=['post'])
    def take(self, request, pk=None):
        try:
            order = services.take_order(int(pk), request.user)
        except DomainError as e:
            return Response({'error': {'code': e.default_code, 'message': str(e.detail)}}, status=e.status_code)
        return Response(OrderReadSerializer(order, context={'request': request}).data)

    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        order = self.get_object()
        try:
            order = services.start_work(order, request.user)
        except DomainError as e:
            return Response({'error': {'code': e.default_code, 'message': str(e.detail)}}, status=e.status_code)
        return Response(OrderReadSerializer(order, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='mark-done')
    def mark_done(self, request, pk=None):
        order = self.get_object()
        try:
            order = services.mark_done(order, request.user)
        except DomainError as e:
            return Response({'error': {'code': e.default_code, 'message': str(e.detail)}}, status=e.status_code)
        return Response(OrderReadSerializer(order, context={'request': request}).data)

    @action(detail=True, methods=['post'])
    def confirm(self, request, pk=None):
        order = self.get_object()
        try:
            order = services.confirm_by_customer(order, request.user)
        except DomainError as e:
            return Response({'error': {'code': e.default_code, 'message': str(e.detail)}}, status=e.status_code)
        except Exception as e:
            logger.exception('Unexpected error in confirm() for order %s', pk)
            return Response(
                {'error': {'code': 'confirm_error', 'message': f'Не удалось подтвердить: {e}'}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(OrderReadSerializer(order, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='cancel')
    def cancel(self, request, pk=None):
        order = self.get_object()
        try:
            order = services.cancel_order(order, request.user, reason=request.data.get('reason', ''))
        except DomainError as e:
            return Response({'error': {'code': e.default_code, 'message': str(e.detail)}}, status=e.status_code)
        return Response(OrderReadSerializer(order, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='open-dispute')
    def open_dispute(self, request, pk=None):
        order = self.get_object()
        from apps.disputes.services import open_dispute
        try:
            dispute = open_dispute(
                order=order,
                opened_by=request.user,
                reason=request.data.get('reason', ''),
                comment=request.data.get('comment', ''),
            )
        except DomainError as e:
            return Response({'error': {'code': e.default_code, 'message': str(e.detail)}}, status=e.status_code)
        from apps.disputes.serializers import DisputeSerializer
        return Response(DisputeSerializer(dispute).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def emergency(self, request, pk=None):
        self.throttle_scope = 'emergency'
        order = self.get_object()
        from apps.support.services import create_emergency
        try:
            incident = create_emergency(
                order=order,
                created_by=request.user,
                reason=request.data.get('reason', ''),
                priority=request.data.get('priority', 'high'),
            )
        except DomainError as e:
            return Response({'error': {'code': e.default_code, 'message': str(e.detail)}}, status=e.status_code)
        from apps.support.serializers import EmergencyIncidentSerializer
        return Response(EmergencyIncidentSerializer(incident).data, status=status.HTTP_201_CREATED)
