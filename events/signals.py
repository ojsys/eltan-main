"""When someone becomes a member, their badges may already earn the yearly certificate."""

import logging

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from membership.models import Subscription

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Subscription)
def membership_confirmed(sender, instance, **kwargs):
    if instance.payment_status != 'paid' or not instance.user_id:
        return

    def check():
        from . import awards
        try:
            awards.on_membership_confirmed(instance.user)
        except Exception:                                # noqa: BLE001 - a payment must never fail over this
            logger.exception('Could not check the yearly certificate for user %s', instance.user_id)

    transaction.on_commit(check)
