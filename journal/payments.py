"""Recording article processing charges paid through Paystack (JL-T6).

Two things can tell us a charge went through: the author's browser coming back
from Paystack, and Paystack's webhook. The browser may never come back (a closed
tab, a dropped connection), so both paths call ``record_apc_payment`` and
whichever arrives first records the payment; the second finds it done.
"""
import logging

from django.db import transaction

from . import emails
from .models import JournalSettings, Submission, UndeliveredEmail

logger = logging.getLogger(__name__)

PAID = 'paid'
ALREADY_PAID = 'already_paid'
NOT_SUCCESSFUL = 'not_successful'
SHORT = 'short'
WRONG_CURRENCY = 'wrong_currency'
NOT_DUE = 'not_due'


def record_apc_payment(submission, transaction_data, request=None, source='browser'):
    """Record a verified Paystack charge against a manuscript.

    ``transaction_data`` is Paystack's transaction object, from the verify call
    or from a signed webhook. Returns one of the outcome constants above.
    """
    reference = transaction_data.get('reference', '')

    if transaction_data.get('status') != 'success':
        return NOT_SUCCESSFUL

    currency = JournalSettings.load().apc_currency
    if transaction_data.get('currency') and transaction_data['currency'] != currency:
        logger.error('JELTAN APC %s paid in %s, expected %s', reference, transaction_data['currency'], currency)
        return WRONG_CURRENCY

    with transaction.atomic():
        # Locked, so the webhook and the browser cannot both record it and send
        # two receipts.
        submission = Submission.objects.select_for_update().get(pk=submission.pk)

        if submission.apc_status == Submission.APC_PAID:
            return ALREADY_PAID

        if submission.apc_status != Submission.APC_PENDING:
            # Money arrived for a charge that was waived or never raised. Nothing
            # moves, but the office must know so it can refund.
            logger.error('JELTAN APC %s received for %s, but no charge was due',
                         reference, submission.manuscript_id)
            submission.log(
                f'Payment {reference} received, but no charge was due. Refund it through Paystack.',
                is_public=False,
            )
            return NOT_DUE

        # Paystack adds its fee on top, so an overpayment is normal; only a short
        # payment is a problem.
        if transaction_data.get('amount', 0) < int(submission.apc_amount * 100):
            logger.error('JELTAN APC %s short for %s', reference, submission.manuscript_id)
            submission.log(
                f'Payment {reference} was short of the article processing charge.',
                is_public=False,
            )
            return SHORT

        submission.mark_apc_paid(reference)
        submission.log(
            'Article processing charge paid'
            + (' (confirmed by Paystack)' if source == 'webhook' else '')
        )
        transaction.on_commit(
            lambda: emails.deliver(submission, UndeliveredEmail.APC_RECEIPT, request=request)
        )

    return PAID


def handle_webhook(event_data):
    """A Paystack webhook event for a JELTAN charge. True when it is one of ours."""
    data = event_data.get('data') or {}
    submission = Submission.for_apc_reference(data.get('reference'))
    if submission is None:
        return False
    if event_data.get('event') == 'charge.success':
        outcome = record_apc_payment(submission, data, source='webhook')
        logger.info('JELTAN APC webhook %s: %s', data.get('reference'), outcome)
    return True
