"""Email registrants what is due: day-before reminders, and surveys that have just opened.

Run it hourly from cron; each registrant gets each email once however often it runs:

    0 * * * * cd /path/to/eltan2 && ELTAN_ENV=production venv/bin/python manage.py send_event_reminders

The survey window is timed from the end of the event, not from this email, so a
late or missed run shortens nobody's window but may leave them less notice.
"""

from datetime import timedelta

from django.core.management.base import BaseCommand

from events import services


class Command(BaseCommand):
    help = ('Remind registrants of events starting within the next 24 hours, and invite those whose '
            'event has just ended to its survey.')

    def add_arguments(self, parser):
        parser.add_argument('--hours', type=int, default=24, help='How far ahead to look for reminders (default 24).')
        parser.add_argument('--dry-run', action='store_true', help='List who would be emailed, send nothing.')

    def handle(self, *args, hours, dry_run, **options):
        self.deliver('reminder', services.due_reminders(window=timedelta(hours=hours)), services.send_reminder, dry_run)
        self.deliver('survey invitation', services.due_survey_invitations(), services.send_activity_invitation, dry_run)

    def deliver(self, what, due, send, dry_run):
        sent = failed = 0
        for registration in due:
            if dry_run:
                self.stdout.write(f'Would send {what} to {registration.email} — {registration.event.event_title}')
                continue
            ok, error = send(registration)
            if ok:
                sent += 1
            else:
                failed += 1
                self.stderr.write(f'Failed {what} to {registration.email}: {error}')
        if not dry_run:
            self.stdout.write(f'{sent} {what}(s) sent, {failed} failed.')
