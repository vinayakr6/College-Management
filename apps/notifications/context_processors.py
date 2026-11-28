from .models import InAppNotification


def unread_notifications(request):
    """Injects unread notification count into authenticated templates safely."""
    if getattr(request, 'user', None) and request.user.is_authenticated:
        try:
            cnt = InAppNotification.objects.filter(recipient=request.user, is_read=False).count()
        except Exception:
            cnt = 0
        return {'unread_notifications_count': cnt}
    return {'unread_notifications_count': 0}
