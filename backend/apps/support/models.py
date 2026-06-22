from django.conf import settings
from django.db import models


class EmergencyStatus(models.TextChoices):
    OPEN = 'open', 'Open'
    IN_REVIEW = 'in_review', 'In review'
    RESOLVED = 'resolved', 'Resolved'
    REJECTED = 'rejected', 'Rejected'


class EmergencyPriority(models.TextChoices):
    NORMAL = 'normal', 'Normal'
    HIGH = 'high', 'High'
    CRITICAL = 'critical', 'Critical'


class EmergencyIncident(models.Model):
    order = models.ForeignKey('orders.Order', on_delete=models.PROTECT, related_name='incidents')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='incidents_created',
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='incidents_as_customer',
    )
    master = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='incidents_as_master',
    )
    support_operator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='incidents_handled',
    )
    reason = models.TextField()
    status = models.CharField(max_length=16, choices=EmergencyStatus.choices, default=EmergencyStatus.OPEN)
    priority = models.CharField(max_length=10, choices=EmergencyPriority.choices, default=EmergencyPriority.HIGH)
    # Статус заказа до перевода в emergency_flagged — используется при close_incident,
    # чтобы вернуть заказ в осмысленное состояние, а не оставить его подвешенным.
    previous_order_status = models.CharField(max_length=32, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    handled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'emergency_incidents'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'priority']),
        ]


class SupportActionType(models.TextChoices):
    FULL_REFUND = 'full_refund', 'Full refund'
    PARTIAL_REFUND = 'partial_refund', 'Partial refund'
    PAY_MASTER = 'pay_master', 'Pay master'
    BLOCK_MASTER = 'block_master', 'Block master'
    BLOCK_CUSTOMER = 'block_customer', 'Block customer'
    UNBLOCK_USER = 'unblock_user', 'Unblock user'
    CLOSE_INCIDENT = 'close_incident', 'Close incident'
    FORCE_CLOSE_ORDER = 'force_close_order', 'Force close order'


class SupportActionLog(models.Model):
    support_operator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='support_actions',
    )
    order = models.ForeignKey('orders.Order', on_delete=models.PROTECT, related_name='support_actions', null=True, blank=True)
    incident = models.ForeignKey(EmergencyIncident, on_delete=models.SET_NULL, null=True, blank=True, related_name='actions')
    dispute = models.ForeignKey('disputes.Dispute', on_delete=models.SET_NULL, null=True, blank=True, related_name='support_actions')
    action_type = models.CharField(max_length=24, choices=SupportActionType.choices)
    comment = models.TextField(blank=True, default='')
    previous_status = models.CharField(max_length=32, blank=True, default='')
    new_status = models.CharField(max_length=32, blank=True, default='')
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'support_action_log'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['support_operator', 'created_at']),
            models.Index(fields=['action_type']),
        ]
