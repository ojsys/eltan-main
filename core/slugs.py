"""Slugs that always save: unique, and within the field's length."""

from django.utils.text import slugify


def unique_slug(instance, source, field='slug', fallback='item'):
    """A slug from `source` that no other row of the model uses, cut to fit the field.

    Two news items called "English Connects Workshop" become
    english-connects-workshop and english-connects-workshop-2, instead of the
    second one failing to save with a duplicate-key error.
    """
    model = type(instance)
    max_length = model._meta.get_field(field).max_length or 50
    base = slugify(source or '')[:max_length].strip('-') or fallback
    others = model._default_manager.exclude(pk=instance.pk) if instance.pk else model._default_manager.all()
    candidate, n = base, 2
    while others.filter(**{field: candidate}).exists():
        suffix = f'-{n}'
        candidate = f'{base[:max_length - len(suffix)].rstrip("-")}{suffix}'
        n += 1
    return candidate
