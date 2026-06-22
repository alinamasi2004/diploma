from celery import shared_task
from django.utils import timezone

from .models import OTPCode


@shared_task
def expire_old_otps():
    """Mark stale OTPs as used."""
    OTPCode.objects.filter(is_used=False, expires_at__lt=timezone.now()).update(is_used=True)
