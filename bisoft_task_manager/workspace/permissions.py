from django.core.exceptions import PermissionDenied
from .models import ProjectMembership

ROLE_LEVEL = {
    ProjectMembership.Role.VIEWER: 1,
    ProjectMembership.Role.EDITOR: 2,
    ProjectMembership.Role.ADMIN: 3,
}


def membership_for(user, project):
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return "SUPER"
    if project.organization_id and project.organization.owner_id == user.id:
        return "SUPER"
    return ProjectMembership.objects.filter(project=project, user=user).first()


def can_view(user, project):
    return bool(membership_for(user, project))


def has_role(user, project, minimum_role):
    membership = membership_for(user, project)
    if membership == "SUPER":
        return True
    if not membership:
        return False
    return ROLE_LEVEL[membership.role] >= ROLE_LEVEL[minimum_role]


def require_view(user, project):
    if not can_view(user, project):
        raise PermissionDenied("You are not a member of this project.")


def require_editor(user, project):
    if not has_role(user, project, ProjectMembership.Role.EDITOR):
        raise PermissionDenied("Editor permission is required.")


def require_project_admin(user, project):
    if not has_role(user, project, ProjectMembership.Role.ADMIN):
        raise PermissionDenied("Project Admin permission is required.")
