"""Past-year subscriptions end on 31 August of their own year.

A subscription for a year that had already ended (a member catching up on a
missed 2023-2024, say) could be given the renewal rule's 365 days from the day
it was taken out, which quietly extended the member's current membership. The
rule is fixed in Subscription.calculate_eltan_dates; this corrects the rows it
already wrote. Nothing else is touched: only rows whose year ended before they
were taken out, and whose end date is not that year's end.
"""

import re
from datetime import date

from django.db import migrations

YEAR_RE = re.compile(r'^(\d{4})\s*[-/]\s*(\d{4})$')


def year_end(label, settings_by_label):
    setting = settings_by_label.get(label)
    if setting and setting.end_date:
        return setting.end_date
    match = YEAR_RE.match(label or '')
    return date(int(match.group(1)) + 1, 8, 31) if match else None


def forwards(apps, schema_editor):
    Subscription = apps.get_model('membership', 'Subscription')
    ELTANYearSetting = apps.get_model('membership', 'ELTANYearSetting')
    settings_by_label = {s.eltan_year: s for s in ELTANYearSetting.objects.all()}
    fixed = 0
    for subscription in Subscription.objects.exclude(start_date__isnull=True).exclude(end_date__isnull=True).iterator():
        end = year_end(subscription.eltan_year, settings_by_label)
        if end and end < subscription.start_date and subscription.end_date != end:
            Subscription.objects.filter(pk=subscription.pk).update(end_date=end)
            fixed += 1
    if fixed:
        print(f'\n  Corrected the end date of {fixed} past-year subscription(s) to 31 August of their year.')


class Migration(migrations.Migration):

    dependencies = [
        ('membership', '0066_eltanconference_certificate_name_baseline_and_more'),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
