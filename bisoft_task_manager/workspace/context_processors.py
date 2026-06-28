from .models import ProjectMembership
from .services import OrganizationService, ProjectService


def navigation_projects(request):
    if not request.user.is_authenticated:
        return {"nav_projects": []}
    organization = OrganizationService.for_user(request.user)
    can_create_project = OrganizationService.is_admin(request.user, organization)
    qs = ProjectService.visible_for_user(request.user)
    return {
        "nav_projects": qs.order_by("name")[:20],
        "active_organization": organization,
        "can_create_project": can_create_project,
        "can_view_user_list": can_create_project or ProjectMembership.objects.filter(
            user=request.user,
            role=ProjectMembership.Role.ADMIN,
        ).exists(),
        "unread_notifications_count": request.user.notifications.filter(is_read=False).count(),
        "recent_notifications": request.user.notifications.select_related("actor", "project", "task")[:8],
    }
