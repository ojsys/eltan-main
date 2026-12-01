"""Seed the event types, the Event managers group, and attendance for past activity.

Before this migration a certificate was earned by completing the post-event
activity, which includes the attendance code. Attendance is now its own record
and certificates are issued only against it, so everyone who already completed
the activity is marked as attended by self check-in, at the time they did it.
"""

from django.db import migrations

EVENT_TYPES = ['Webinar', 'Seminar', 'Training', 'Conference', 'Other']

GROUP = 'Event managers'
# Create and run events, mark attendance, issue certificates; gallery permissions
# are added with the gallery.
GROUP_PERMISSIONS = {
    'membership': ['events'],
    'events': [
        'eventsetup', 'eventquestion', 'eventspeaker', 'eventregistration',
        'eventresponse', 'eventanswer', 'eventcertificate',
    ],
}
READ_ONLY = {'events': ['eventtype', 'certificatetemplate', 'certificatelog']}


def forwards(apps, schema_editor):
    EventType = apps.get_model('events', 'EventType')
    for order, name in enumerate(EVENT_TYPES):
        EventType.objects.get_or_create(slug=name.lower(), defaults={'name': name, 'order': order})

    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')
    ContentType = apps.get_model('contenttypes', 'ContentType')
    group, _ = Group.objects.get_or_create(name=GROUP)
    wanted = []
    for app_label, models in GROUP_PERMISSIONS.items():
        for model in models:
            content_type, _ = ContentType.objects.get_or_create(app_label=app_label, model=model)
            for action in ('add', 'change', 'delete', 'view'):
                permission, _ = Permission.objects.get_or_create(
                    content_type=content_type, codename=f'{action}_{model}',
                    defaults={'name': f'Can {action} {model}'},
                )
                wanted.append(permission)
    for app_label, models in READ_ONLY.items():
        for model in models:
            content_type, _ = ContentType.objects.get_or_create(app_label=app_label, model=model)
            permission, _ = Permission.objects.get_or_create(
                content_type=content_type, codename=f'view_{model}', defaults={'name': f'Can view {model}'},
            )
            wanted.append(permission)
    group.permissions.add(*wanted)

    EventRegistration = apps.get_model('events', 'EventRegistration')
    for registration in EventRegistration.objects.filter(response__isnull=False, attended_at__isnull=True):
        registration.attended_at = registration.response.submitted_at
        registration.attendance_method = 'self'
        registration.save(update_fields=['attended_at', 'attendance_method'])


def backwards(apps, schema_editor):
    apps.get_model('auth', 'Group').objects.filter(name=GROUP).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('events', '0002_types_speakers_waitlist_attendance'),
        ('auth', '0012_alter_user_first_name_max_length'),
        ('contenttypes', '0002_remove_content_type_name'),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
