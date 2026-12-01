"""Event managers run the gallery too (PRD roles table: 'manage gallery albums')."""

from django.db import migrations

MODELS = ['album', 'photo']


def forwards(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')
    ContentType = apps.get_model('contenttypes', 'ContentType')
    group, _ = Group.objects.get_or_create(name='Event managers')
    for model in MODELS:
        content_type, _ = ContentType.objects.get_or_create(app_label='gallery', model=model)
        for action in ('add', 'change', 'delete', 'view'):
            permission, _ = Permission.objects.get_or_create(
                content_type=content_type, codename=f'{action}_{model}', defaults={'name': f'Can {action} {model}'},
            )
            group.permissions.add(permission)


class Migration(migrations.Migration):

    dependencies = [
        ('gallery', '0001_initial'),
        ('events', '0003_seed_types_group_attendance'),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
