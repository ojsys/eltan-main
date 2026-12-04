"""Test helpers shared across apps."""

from datetime import timedelta

from django.utils import timezone


def make_current_member(user):
    """Give `user` a paid subscription covering today, so members-only features open."""
    from .models import Subscription

    subscription = Subscription.objects.create(
        user=user, eltan_year='2026-2027', payment_status='paid',
        membership_type='New Membership', end_date=timezone.localdate() + timedelta(days=200),
    )
    Subscription.objects.filter(pk=subscription.pk).update(start_date=timezone.localdate() - timedelta(days=10))
    return user
