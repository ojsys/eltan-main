"""Who may do what on the staff desk.

The desk is another door to the same rooms as the Django admin, so it asks the
same questions: a staff account, and the model permission for each thing. What
someone changes here is written to the admin's own history.
"""

from functools import wraps

from django.contrib.admin.models import LogEntry
from django.contrib.auth.views import redirect_to_login
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied


def can(user, action, model):
    return user.has_perm(f'{model._meta.app_label}.{action}_{model._meta.model_name}')


def staff_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not (request.user.is_active and request.user.is_staff):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapped


def require(user, action, *models):
    if not all(can(user, action, model) for model in models):
        raise PermissionDenied


def record(request, obj, flag, message=''):
    """Add to the history shown on the object's admin page."""
    LogEntry.objects.log_action(
        user_id=request.user.pk, content_type_id=ContentType.objects.get_for_model(obj).pk,
        object_id=obj.pk, object_repr=str(obj)[:200], action_flag=flag, change_message=message or 'Staff desk',
    )
