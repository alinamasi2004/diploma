import logging
from celery import shared_task
from django.db import transaction
from django.utils import timezone

from .models import Payout, PayoutStatus
from .providers import get_payment_provider

logger = logging.getLogger('homeservice.payments')


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def scheduled_payout(self, payout_id: int):
    """Idempotently complete a scheduled payout via the configured provider."""
    try:
        with transaction.atomic():
            payout = Payout.objects.select_for_update().get(pk=payout_id)
            if payout.status not in (PayoutStatus.PENDING, PayoutStatus.SCHEDULED):
                return f'noop: {payout.status}'
            provider = get_payment_provider()
            res = provider.payout(payout.amount, payout.master_id)
            if not res.success:
                payout.status = PayoutStatus.FAILED
                payout.save(update_fields=['status', 'updated_at'])
                raise Exception('Provider payout failed')
            payout.provider_payout_id = res.provider_payment_id
            payout.status = PayoutStatus.PAID
            payout.paid_at = timezone.now()
            payout.save()
            return 'ok'
    except Exception as exc:
        logger.exception('Payout task failed: %s', exc)
        raise self.retry(exc=exc)
