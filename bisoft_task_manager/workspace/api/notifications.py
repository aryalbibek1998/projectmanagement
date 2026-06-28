from django.shortcuts import get_object_or_404

from .serializers import notification_data
from .utils import api_response, jwt_required, method_required


@jwt_required
@method_required("GET")
def notification_list(request):
    notifications = request.user.notifications.select_related("actor", "project", "task")[:80]
    return api_response({
        "unread_count": request.user.notifications.filter(is_read=False).count(),
        "notifications": [notification_data(item) for item in notifications],
    })


@jwt_required
@method_required("POST")
def notification_read(request, notification_id):
    notification = get_object_or_404(request.user.notifications, pk=notification_id)
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=["is_read"])
    return api_response(notification_data(notification))
