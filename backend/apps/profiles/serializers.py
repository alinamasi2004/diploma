from django.contrib.gis.geos import Point
from rest_framework import serializers

from apps.categories.models import ServiceCategory

from .models import Profile, MasterProfile


class ProfileSerializer(serializers.ModelSerializer):
    phone = serializers.CharField(source='user.phone', read_only=True)
    role = serializers.CharField(source='user.role', read_only=True)
    display_name = serializers.CharField(read_only=True)

    class Meta:
        model = Profile
        fields = (
            'id', 'phone', 'role', 'first_name', 'last_name', 'display_name',
            'avatar', 'rating', 'reviews_count', 'created_at', 'updated_at',
        )
        read_only_fields = ('id', 'phone', 'role', 'rating', 'reviews_count', 'created_at', 'updated_at')


class MasterProfileSerializer(serializers.ModelSerializer):
    phone = serializers.CharField(source='user.phone', read_only=True)
    categories_ids = serializers.PrimaryKeyRelatedField(
        many=True, write_only=True, source='categories', required=False,
        queryset=ServiceCategory.objects.filter(is_active=True),
    )
    categories = serializers.SerializerMethodField()
    base_lat = serializers.FloatField(required=False, write_only=True)
    base_lng = serializers.FloatField(required=False, write_only=True)
    latitude = serializers.SerializerMethodField()
    longitude = serializers.SerializerMethodField()
    is_configured = serializers.SerializerMethodField()

    class Meta:
        model = MasterProfile
        fields = (
            'id', 'phone', 'work_radius_km', 'base_address',
            'base_lat', 'base_lng', 'latitude', 'longitude',
            'categories', 'categories_ids',
            'is_verified', 'completed_orders_count', 'arbitration_score',
            'is_available', 'bio', 'is_configured',
            'created_at', 'updated_at',
        )
        read_only_fields = (
            'id', 'phone', 'is_verified', 'completed_orders_count',
            'arbitration_score', 'created_at', 'updated_at',
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    def get_categories(self, obj):
        from apps.categories.serializers import ServiceCategorySerializer
        return ServiceCategorySerializer(obj.categories.all(), many=True).data

    def get_latitude(self, obj):
        return obj.base_location.y if obj.base_location else None

    def get_longitude(self, obj):
        return obj.base_location.x if obj.base_location else None

    def get_is_configured(self, obj):
        return obj.is_configured()

    def update(self, instance, validated_data):
        lat = validated_data.pop('base_lat', None)
        lng = validated_data.pop('base_lng', None)
        categories = validated_data.pop('categories', None)

        for k, v in validated_data.items():
            setattr(instance, k, v)
        if lat is not None and lng is not None:
            if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
                raise serializers.ValidationError({'base_lat': 'Invalid coordinates.'})
            instance.base_location = Point(float(lng), float(lat), srid=4326)
        instance.save()
        if categories is not None:
            instance.categories.set(categories)
        return instance


class PublicMasterSerializer(serializers.ModelSerializer):
    """Public view of a master — no exact location, only city/area."""
    display_name = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()
    reviews_count = serializers.SerializerMethodField()
    categories = serializers.SerializerMethodField()

    class Meta:
        model = MasterProfile
        fields = (
            'id', 'display_name', 'is_verified',
            'completed_orders_count', 'rating', 'reviews_count', 'bio',
            'categories',
        )

    def get_display_name(self, obj):
        return getattr(obj.user.profile, 'display_name', obj.user.phone)

    def get_rating(self, obj):
        return float(getattr(obj.user.profile, 'rating', 0))

    def get_reviews_count(self, obj):
        return getattr(obj.user.profile, 'reviews_count', 0)

    def get_categories(self, obj):
        from apps.categories.serializers import ServiceCategorySerializer
        return ServiceCategorySerializer(obj.categories.all(), many=True).data
