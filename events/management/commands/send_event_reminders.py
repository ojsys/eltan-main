"""Email confirmed registrants whose event starts within the next 24 hours.

Run it hourly from cron; each registrant gets one reminder however often it runs:

    0 * * * * cd /path/to/eltan2 && ELTAN_ENV=production venv/bin/python manage.py send_event_reminders
"""

from datetime import timedelta

from django.core.management.base import BaseCommand

from events import services


class Command(BaseCommand):
    help = 'Send the day-before reminder to registrants of events starting within the next 24 hours.'

    def add_arguments(self, parser):
        parser.add_argument('--hours', type=int, default=24, help='How far ahead to look (default 24).')
        parser.add_argument('--dry-run', action='store_true', help='List who would be reminded, send nothing.')

    def handle(self, *args, hours, dry_run, **options):
        due = services.due_reminders(window=timedelta(hours=hours))
        sent = failed = 0
        for registration in due:
            if dry_run:
                self.stdout.write(f'Would remind {registration.email} — {registration.event.event_title}')
                continue
            ok, error = services.send_reminder(registration)
            if ok:
                sent += 1
            else:
                failed += 1
                self.stderr.write(f'Failed {registration.email}: {error}')
        if not dry_run:
            self.stdout.write(f'{sent} reminder(s) sent, {failed} failed.')
