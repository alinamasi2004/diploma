from rest_framework import serializers, viewsets
from rest_framework.permissions import IsAuthenticated

from apps.common.permissions import IsSupportOrReadOnly

from .models import ServiceCategory


class ServiceCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceCategory
        fields = ('id', 'name', 'slug', 'description', 'icon', 'is_active', 'created_at')
        read_only_fields = ('created_at',)


class ServiceCategoryViewSet(viewsets.ModelViewSet):
    queryset = ServiceCategory.objects.filter(is_active=True)
    serializer_class = ServiceCategorySerializer
    permission_classes = [IsSupportOrReadOnly]
    pagination_class = None

    def get_queryset(self):
        qs = ServiceCategory.objects.all()
        if self.request.method == 'GET' and not (
            getattr(self.request.user, 'is_support', False)
        ):
            qs = qs.filter(is_active=True)
        return qs.order_by('name')
