from django.conf import settings
from django.db import models


class DisputeStatus(models.TextChoices):
    OPENED = 'opened', 'Opened'
    VOTING = 'voting', 'Voting'
    RESOLVED = 'resolved', 'Resolved'
    CANCELLED = 'cancelled', 'Cancelled'


class DisputeResolution(models.TextChoices):
    PAY_MASTER = 'pay_master', 'Pay master'
    PARTIAL_REFUND = 'partial_refund', 'Partial refund'
    FULL_REFUND = 'full_refund', 'Full refund'


class Dispute(models.Model):
    order = models.OneToOneField('orders.Order', on_delete=models.CASCADE, related_name='dispute')
    opened_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='disputes_opened')
    reason = models.TextField()
    comment = models.TextField(blank=True, default='')
    status = models.CharField(max_length=16, choices=DisputeStatus.choices, default=DisputeStatus.OPENED)
    resolution = models.CharField(max_length=20, choices=DisputeResolution.choices, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'disputes'


class DisputeJudge(models.Model):
    dispute = models.ForeignKey(Dispute, on_delete=models.CASCADE, related_name='judges')
    master = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='judge_assignments')
    vote = models.CharField(max_length=20, choices=DisputeResolution.choices, null=True, blank=True)
    comment = models.TextField(blank=True, default='')
    assigned_at = models.DateTimeField(auto_now_add=True)
    voted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'dispute_judges'
        constraints = [
            models.UniqueConstraint(fields=['dispute', 'master'], name='unique_judge_per_dispute'),
        ]
