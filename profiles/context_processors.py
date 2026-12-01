def network(request):
    """The unread-notification count for the navbar badge."""
    user = getattr(request, 'user', None)
    if not user or not user.is_authenticated:
        return {}
    from .services import unread_count

    return {'network_unread': unread_count(user)}
