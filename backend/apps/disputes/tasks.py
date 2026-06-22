from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from .models import Dispute, DisputeStatus


@shared_task
def auto_escalate_long_open_disputes():
    """Mark long open disputes (>48h, no resolution) for support attention."""
    threshold = timezone.now() - timedelta(hours=48)
    stuck = Dispute.objects.filter(
        status__in=[DisputeStatus.OPENED, DisputeStatus.VOTING],
        created_at__lt=threshold,
    )
    from apps.notifications.services import notify_support_role
    count = 0
    for d in stuck:
        notify_support_role(
            type_='dispute_escalation',
            title=f'Dispute #{d.id} stuck',
            body=f'No resolution after 48h on order #{d.order_id}.',
            payload={'dispute_id': d.id, 'order_id': d.order_id},
        )
        count += 1
    return count


@shared_task
def notify_judges_about_dispute(dispute_id: int):
    from apps.notifications.services import notify_user
    try:
        d = Dispute.objects.get(pk=dispute_id)
    except Dispute.DoesNotExist:
        return 0
    n = 0
    for judge in d.judges.select_related('master').all():
        notify_user(
            judge.master,
            type_='judge_assigned',
            title='Dispute awaiting your vote',
            body=f'Dispute #{d.id}: please vote.',
            payload={'dispute_id': d.id, 'order_id': d.order_id},
        )
        n += 1
    return n
