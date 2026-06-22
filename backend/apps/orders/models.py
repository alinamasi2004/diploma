from decimal import Decimal

from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.core.validators import MinValueValidator
from django.db import models

from apps.common.models import TimestampedModel


class OrderStatus(models.TextChoices):
    CREATED = 'created', 'Created'
    PAYMENT_PENDING = 'payment_pending', 'Payment pending'  # deprecated
    PUBLISHED = 'published', 'Published'
    ASSIGNED = 'assigned', 'Assigned'
    PAID = 'paid', 'Paid'
    IN_PROGRESS = 'in_progress', 'In progress'
    WORK_MARKED_DONE = 'work_marked_done', 'Work marked done'
    CONFIRMED = 'confirmed', 'Confirmed'
    DISPUTE_OPENED = 'dispute_opened', 'Dispute opened'
    EMERGENCY_FLAGGED = 'emergency_flagged', 'Emergency flagged'
    RESOLVED_PAID = 'resolved_paid', 'Resolved — paid to master'
    RESOLVED_PARTIAL = 'resolved_partial', 'Resolved — partial refund'
    RESOLVED_REFUND = 'resolved_refund', 'Resolved — full refund'
    CANCELLED = 'cancelled', 'Cancelled'
    BLOCKED = 'blocked', 'Blocked'


# Terminal statuses — no further transitions allowed via domain methods.
TERMINAL_STATUSES = {
    OrderStatus.CONFIRMED,
    OrderStatus.RESOLVED_PAID,
    OrderStatus.RESOLVED_PARTIAL,
    OrderStatus.RESOLVED_REFUND,
    OrderStatus.CANCELLED,
    OrderStatus.BLOCKED,
}


class Order(TimestampedModel):
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='customer_orders',
    )
    master = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='master_orders',
    )
    category = models.ForeignKey(
        'categories.ServiceCategory',
        on_delete=models.PROTECT,
        related_name='orders',
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    address_full = models.CharField(max_length=500)
    address_public_area = models.CharField(
        max_length=200, blank=True, default='',
        help_text='Public area like neighbourhood — shown before assignment.',
    )
    location = gis_models.PointField(geography=True)
    price = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    status = models.CharField(
        max_length=20, choices=OrderStatus.choices, default=OrderStatus.CREATED, db_index=True,
    )

    assigned_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    done_marked_at = models.DateTimeField(null=True, blank=True)
    can_confirm_after = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    emergency_flagged_at = models.DateTimeField(null=True, blank=True)
    dispute_opened_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'orders'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['customer', 'status']),
            models.Index(fields=['master', 'status']),
        ]

    def __str__(self):
        return f'Order #{self.pk} [{self.status}]'

    @property
    def latitude(self):
        return self.location.y if self.location else None

    @property
    def longitude(self):
        return self.location.x if self.location else None

    @property
    def is_locked_for_completion(self) -> bool:
        return self.status in (OrderStatus.DISPUTE_OPENED, OrderStatus.EMERGENCY_FLAGGED)
