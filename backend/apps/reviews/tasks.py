from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.db.models import Count, Q
from django.utils import timezone

from .models import Review
from .services import force_publish_unpaired


@shared_task
def publish_pending_reviews():
    """Auto-publish reviews older than REVIEW_AUTO_PUBLISH_DAYS days that
    are still unpaired."""
    threshold = timezone.now() - timedelta(days=settings.REVIEW_AUTO_PUBLISH_DAYS)
    # Orders where there's at least one unpublished review older than threshold.
    order_ids = (
        Review.objects.filter(is_published=False, created_at__lt=threshold)
        .values_list('order_id', flat=True)
        .distinct()
    )
    from apps.orders.models import Order
    count = 0
    for order in Order.objects.filter(pk__in=list(order_ids)):
        count += force_publish_unpaired(order)
    return count


@shared_task
def auto_publish_reviews_after_deadline():
    """Alias kept for naming-spec parity."""
    return publish_pending_reviews()
