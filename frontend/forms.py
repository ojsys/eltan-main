"""Describe a Django form (or formset) for the React <DjangoForm> component.

The page draws the fields from this description and posts them back as an
ordinary form (multipart), so Django's own validation runs exactly as before
and its errors come back in the same description. Used for the many plain
forms in the journal's author, reviewer and editorial pages.
"""
from django import forms

from .inertia import PropsEncoder

_INPUT_TYPES = {
    forms.EmailInput: 'email', forms.URLInput: 'url', forms.NumberInput: 'number',
    forms.PasswordInput: 'password', forms.DateInput: 'date', forms.DateTimeInput: 'datetime-local',
    forms.TimeInput: 'time',
}


class RichTextarea(forms.Textarea):
    """HTML edited with the page's formatting toolbar (components/RichText.jsx)."""


def _kind(field):
    widget = field.widget
    if isinstance(widget, RichTextarea):
        return 'richtext'
    if isinstance(widget, forms.HiddenInput):
        return 'hidden'
    if isinstance(widget, forms.CheckboxSelectMultiple):
        return 'checkboxes'
    if isinstance(widget, forms.RadioSelect):
        return 'radio'
    if isinstance(widget, forms.SelectMultiple):
        return 'multiselect'
    if isinstance(widget, forms.Select):
        return 'select'
    if isinstance(widget, forms.CheckboxInput):
        return 'checkbox'
    if isinstance(widget, forms.ClearableFileInput) or isinstance(widget, forms.FileInput):
        return 'files' if getattr(widget, 'allow_multiple_selected', False) else 'file'
    if isinstance(widget, forms.Textarea):
        return 'textarea'
    for widget_class, kind in _INPUT_TYPES.items():
        if isinstance(widget, widget_class):
            return widget.attrs.get('type') or kind
    return widget.attrs.get('type') or 'text'


def _plain(value):
    """A field value as something JSON and an <input> can hold."""
    if value is None:
        return ''
    if isinstance(value, bool):
        return value
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value]
    if hasattr(value, 'pk'):
        return str(value.pk)
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    return str(value)


def field_schema(bound):
    field = bound.field
    kind = _kind(field)
    value = bound.value()
    data = {
        'name': bound.html_name,
        'label': str(bound.label or ''),
        'kind': kind,
        'required': field.required,
        'help': str(field.help_text or ''),
        'error': str(bound.errors[0]) if bound.errors else '',
        'attrs': {k: v for k, v in field.widget.attrs.items() if k in ('placeholder', 'rows', 'accept', 'min', 'max', 'step', 'maxlength')},
    }
    if kind in ('select', 'radio', 'checkboxes', 'multiselect'):
        choices = getattr(field, 'choices', None) or getattr(field.widget, 'choices', None) or []
        data['choices'] = [{'value': _plain(v), 'label': str(label)} for v, label in choices]
    if kind in ('file', 'files'):
        current = bound.initial if not bound.form.is_bound else None
        data['current'] = getattr(current, 'name', '') or ''
        data['value'] = ''
        # The file already saved, also after a failed submit, so it can be shown or removed.
        saved = bound.initial
        data['currentUrl'] = saved.url if saved and hasattr(saved, 'url') else ''
        data['clearable'] = bool(data['currentUrl']) and not field.required and isinstance(field.widget, forms.ClearableFileInput)
    elif kind == 'checkbox':
        data['value'] = bool(value)
    else:
        data['value'] = _plain(value)
    return data


def form_schema(form):
    """A form's fields, values and errors."""
    return {
        'prefix': form.prefix or '',
        'fields': [field_schema(form[name]) for name in form.fields],
        'error': str(form.non_field_errors()[0]) if form.is_bound and form.non_field_errors() else '',
    }


def formset_schema(formset):
    """An inline formset: its management data, one schema per row, and a blank row to copy."""
    management = formset.management_form
    rows = []
    for form in formset.forms:
        if formset.is_bound or form.instance.pk or form.has_changed() or formset.initial_form_count() == 0:
            rows.append(form_schema(form))
    empty = formset.empty_form
    return {
        'prefix': formset.prefix,
        'rows': rows,
        'empty': form_schema(empty),
        'initial': formset.initial_form_count(),
        'max': formset.max_num,
        'min': formset.min_num,
        'canDelete': formset.can_delete,
        'error': str(formset.non_form_errors()[0]) if formset.is_bound and formset.non_form_errors() else '',
        'management': {f.html_name: _plain(f.value()) for f in management},
    }


__all__ = ['form_schema', 'formset_schema', 'field_schema', 'PropsEncoder']
