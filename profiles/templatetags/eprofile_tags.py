from django import template
from django.utils import timezone
from django.utils.dateformat import format as date_format

register = template.Library()


@register.filter
def ago(moment):
    """Compact age, as social feeds show it: now, 5m, 3h, 2d, 3w, then the date."""
    if not moment:
        return ''
    seconds = (timezone.now() - moment).total_seconds()
    if seconds < 60:
        return 'now'
    if seconds < 3600:
        return f'{int(seconds // 60)}m'
    if seconds < 86400:
        return f'{int(seconds // 3600)}h'
    if seconds < 7 * 86400:
        return f'{int(seconds // 86400)}d'
    if seconds < 5 * 7 * 86400:
        return f'{int(seconds // (7 * 86400))}w'
    local = timezone.localtime(moment)
    return date_format(local, 'j M' if local.year == timezone.localdate().year else 'j M Y')
