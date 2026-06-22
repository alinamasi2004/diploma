from django.contrib.gis.geos import Point
from rest_framework import serializers

from apps.categories.models import ServiceCategory
from apps.categories.serializers import ServiceCategorySerializer
from apps.users.models import UserRole

from .models import Order, OrderStatus


class OrderCreateSerializer(serializers.ModelSerializer):
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=ServiceCategory.objects.filter(is_active=True),
        source='category', write_only=True,
    )
    latitude = serializers.FloatField(write_only=True)
    longitude = serializers.FloatField(write_only=True)

    class Meta:
        model = Order
        fields = (
            'id', 'category_id', 'title', 'description',
            'address_full', 'address_public_area',
            'latitude', 'longitude', 'price',
        )
        read_only_fields = ('id',)

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError('Цена должна быть положительной.')
        if value > 10_000_000:
            raise serializers.ValidationError('Цена слишком высокая.')
        return value

    def validate(self, attrs):
        lat = attrs.get('latitude')
        lng = attrs.get('longitude')
        if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
            raise serializers.ValidationError('Некорректные координаты.')
        return attrs

    def create(self, validated_data):
        lat = validated_data.pop('latitude')
        lng = validated_data.pop('longitude')
        # Customer is always derived from request.user (security).
        user = self.context['request'].user
        validated_data['customer'] = user
        validated_data['location'] = Point(float(lng), float(lat), srid=4326)
        order = Order.objects.create(**validated_data)
        return order


class OrderReadSerializer(serializers.ModelSerializer):
    """Serializer for the order participants and support.

    Address privacy is applied based on `request.user`:
    - Customer of the order: full address always.
    - Assigned master: full address.
    - Other masters (browsing published orders): only public area + rounded coords.
    - Support: full address.
    """
    category = ServiceCategorySerializer(read_only=True)
    customer_id = serializers.IntegerField(read_only=True)
    master_id = serializers.IntegerField(read_only=True)
    latitude = serializers.SerializerMethodField()
    longitude = serializers.SerializerMethodField()
    address_full = serializers.SerializerMethodField()
    can_confirm_now = serializers.SerializerMethodField()
    can_see_full_address = serializers.SerializerMethodField()
    is_address_approximate = serializers.SerializerMethodField()
    distance_km = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = (
            'id', 'customer_id', 'master_id', 'category',
            'title', 'description',
            'address_full', 'address_public_area',
            'latitude', 'longitude', 'price', 'status',
            'created_at', 'updated_at', 'assigned_at', 'started_at',
            'done_marked_at', 'can_confirm_after', 'completed_at',
            'cancelled_at', 'emergency_flagged_at', 'dispute_opened_at',
            'can_confirm_now', 'can_see_full_address', 'is_address_approximate',
            'distance_km',
        )
        read_only_fields = fields

    def _user(self):
        request = self.context.get('request')
        return getattr(request, 'user', None) if request else None

    def _can_see_full(self, obj) -> bool:
        user = self._user()
        if not user or not user.is_authenticated:
            return False
        if user.id == obj.customer_id:
            return True
        if user.id == obj.master_id and obj.master_id is not None:
            return True
        if getattr(user, 'is_support', False):
            return True
        return False

    def get_address_full(self, obj):
        if self._can_see_full(obj):
            return obj.address_full
        # Hide; only public area string is exposed via the separate field.
        return None

    def get_latitude(self, obj):
        if not obj.location:
            return None
        if self._can_see_full(obj):
            return obj.location.y
        # Round to ~1km precision for privacy.
        return round(obj.location.y, 2)

    def get_longitude(self, obj):
        if not obj.location:
            return None
        if self._can_see_full(obj):
            return obj.location.x
        return round(obj.location.x, 2)

    def get_can_confirm_now(self, obj):
        if obj.status != OrderStatus.WORK_MARKED_DONE or obj.is_locked_for_completion:
            return False
        if not obj.can_confirm_after:
            return False
        from django.utils import timezone
        return timezone.now() >= obj.can_confirm_after

    def get_can_see_full_address(self, obj):
        return self._can_see_full(obj)

    def get_is_address_approximate(self, obj):
        return not self._can_see_full(obj)

    def get_distance_km(self, obj):
        # `distance` annotation выставляется в available() через Distance(...)
        d = getattr(obj, 'distance', None)
        if d is None:
            return None
        try:
            return round(d.km, 1)
        except Exception:
            return None


class OrderListShortSerializer(OrderReadSerializer):
    """Shorter representation for lists."""
    class Meta(OrderReadSerializer.Meta):
        fields = (
            'id', 'customer_id', 'master_id', 'category',
            'title', 'address_public_area', 'latitude', 'longitude',
            'price', 'status', 'created_at', 'distance_km',
            'can_see_full_address', 'is_address_approximate',
        )
