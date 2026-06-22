from decimal import Decimal

from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.db import models

from apps.common.models import TimestampedModel


class Profile(TimestampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    first_name = models.CharField(max_length=64, blank=True, default='')
    last_name = models.CharField(max_length=64, blank=True, default='')
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True)
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal('0.00'))
    reviews_count = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'profiles'

    def __str__(self):
        return f'Profile<{self.user.phone}>'

    @property
    def display_name(self) -> str:
        full = f'{self.first_name} {self.last_name}'.strip()
        return full or self.user.phone


class MasterProfile(TimestampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='master_profile',
    )
    categories = models.ManyToManyField(
        'categories.ServiceCategory', blank=True, related_name='masters',
    )
    work_radius_km = models.PositiveIntegerField(default=5)
    base_location = gis_models.PointField(geography=True, null=True, blank=True)
    base_address = models.CharField(max_length=255, blank=True, default='')
    is_verified = models.BooleanField(default=False)
    education_documents = models.FileField(upload_to='docs/', null=True, blank=True)
    completed_orders_count = models.PositiveIntegerField(default=0)
    arbitration_score = models.IntegerField(default=0)
    is_available = models.BooleanField(default=True)
    bio = models.TextField(blank=True, default='')

    class Meta:
        db_table = 'master_profiles'

    def __str__(self):
        return f'MasterProfile<{self.user.phone}>'

    def is_configured(self) -> bool:
        return bool(
            self.base_location
            and self.work_radius_km
            and self.categories.exists()
        )
