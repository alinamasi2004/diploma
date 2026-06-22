"""Two-sided hidden reviews.

Reviews remain hidden until both parties have submitted theirs, at which
point both are published simultaneously. If only one side leaves a review
within the auto-publish window, it gets published anyway.
"""
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Avg, Count, Q
from django.utils import timezone

from apps.common.exceptions import DomainError
from apps.orders.models import Order, OrderStatus

from .models import Review


COMPLETED_STATUSES = {
    OrderStatus.CONFIRMED,
    OrderStatus.RESOLVED_PAID,
    OrderStatus.RESOLVED_PARTIAL,
    OrderStatus.RESOLVED_REFUND,
}


def _resolve_target(order: Order, author):
    """Compute the target user for a review based on order participants."""
    if author.id == order.customer_id:
        if not order.master_id:
            raise DomainError('У заказа нет назначенного мастера.')
        return order.master
    if order.master_id and author.id == order.master_id:
        return order.customer
    raise DomainError('Отзыв могут оставить только участники заказа.')


def submit_review(*, order: Order, author, rating: int, comment: str = '') -> Review:
    if order.status not in COMPLETED_STATUSES:
        raise DomainError('Заказ ещё не завершён.')
    if not (1 <= int(rating) <= 5):
        raise DomainError('Оценка должна быть от 1 до 5.')

    target = _resolve_target(order, author)

    with transaction.atomic():
        if Review.objects.filter(order=order, author=author, target=target).exists():
            raise DomainError('Вы уже оставили отзыв по этому заказу.')
        review = Review.objects.create(
            order=order,
            author=author,
            target=target,
            rating=int(rating),
            comment=comment,
        )
        _maybe_publish_pair(order)
    return review


def _maybe_publish_pair(order: Order) -> None:
    """If both sides have reviewed, publish them and recompute ratings."""
    reviews = list(Review.objects.filter(order=order))
    if len(reviews) < 2:
        return
    # Mark both as published.
    now = timezone.now()
    for r in reviews:
        if not r.is_published:
            r.is_published = True
            r.published_at = now
            r.save(update_fields=['is_published', 'published_at'])
    for r in reviews:
        recompute_target_rating(r.target_id)


def force_publish_unpaired(order: Order) -> int:
    """Auto-publish unpaired reviews after the window. Returns count."""
    now = timezone.now()
    published = 0
    for r in Review.objects.filter(order=order, is_published=False):
        r.is_published = True
        r.published_at = now
        r.save(update_fields=['is_published', 'published_at'])
        recompute_target_rating(r.target_id)
        published += 1
    return published


def recompute_target_rating(user_id: int) -> None:
    from apps.profiles.models import Profile

    agg = Review.objects.filter(target_id=user_id, is_published=True).aggregate(
        avg=Avg('rating'), cnt=Count('id'),
    )
    avg = agg['avg'] or 0
    cnt = agg['cnt'] or 0
    rounded = Decimal(avg).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP) if avg else Decimal('0.00')

    profile, _ = Profile.objects.get_or_create(user_id=user_id)
    profile.rating = rounded
    profile.reviews_count = cnt
    profile.save(update_fields=['rating', 'reviews_count', 'updated_at'])
