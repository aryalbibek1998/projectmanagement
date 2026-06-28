from django.db.models import Count, Q

from workspace.models import Task
from workspace.services import BoardService, ProjectService

from .serializers import project_data, task_data, user_data
from .utils import api_response, jwt_required, method_required


@jwt_required
@method_required("GET")
def dashboard(request):
    projects = ProjectService.visible_for_user(request.user).select_related("owner").annotate(task_count=Count("tasks", distinct=True)).order_by("name")
    done_keys = BoardService.done_keys(projects)
    active_tasks = Task.objects.filter(
        Q(assignee=request.user) | Q(qa_assignee=request.user),
        project__in=projects,
    ).exclude(status__in=done_keys).select_related("project", "plan", "assignee", "qa_assignee", "created_by")[:20]

    return api_response({
        "user": user_data(request.user),
        "projects": [{**project_data(project), "task_count": project.task_count} for project in projects],
        "active_tasks": [task_data(task) for task in active_tasks],
    })
