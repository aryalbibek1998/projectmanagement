from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404

from workspace.models import Plan, Project, ProjectMembership, Task
from workspace.notifications import NotificationService
from workspace.permissions import has_role, require_view
from workspace.services import ActivityService, BoardService, ProjectService, TaskPolicyService

from .serializers import activity_data, membership_data, plan_data, project_data, status_data, task_data
from .utils import api_error, api_response, json_body, jwt_required, method_required


@jwt_required
@method_required("GET")
def project_list(request):
    projects = ProjectService.visible_for_user(request.user).select_related("owner").order_by("name")
    return api_response([project_data(project) for project in projects])


@jwt_required
@method_required("GET")
def project_detail(request, project_id):
    project = get_object_or_404(Project.objects.select_related("owner"), pk=project_id)
    require_view(request.user, project)
    statuses = list(BoardService.active_statuses(project))
    done_keys = [status.key for status in statuses if status.is_done] or [Task.Status.DONE]
    stats = project.tasks.aggregate(
        total=Count("id"),
        task_log=Count("id", filter=Q(plan__isnull=True)),
        done=Count("id", filter=Q(status__in=done_keys)),
        estimated_minutes=Sum("estimated_minutes"),
        actual_minutes=Sum("actual_minutes"),
    )
    return api_response({
        "project": project_data(project),
        "stats": stats,
        "statuses": [status_data(status) for status in statuses],
        "plans": [plan_data(plan) for plan in project.plans.order_by("-sequence", "-created_at")],
        "members": [membership_data(item) for item in project.memberships.select_related("user")],
        "can_edit": has_role(request.user, project, ProjectMembership.Role.EDITOR),
        "can_admin": has_role(request.user, project, ProjectMembership.Role.ADMIN),
    })


@jwt_required
@method_required("GET")
def plan_board(request, project_id, plan_id):
    project = get_object_or_404(Project, pk=project_id)
    require_view(request.user, project)
    plan = get_object_or_404(Plan, pk=plan_id, project=project)
    statuses = list(BoardService.active_statuses(project))
    tasks = plan.tasks.filter(parent__isnull=True).select_related("assignee", "qa_assignee", "created_by").order_by("task_type", "status", "order")
    board = []
    for status in statuses:
        board.append({
            "status": status_data(status),
            "standard_tasks": [task_data(task) for task in tasks if task.status == status.key and task.task_type == Task.TaskType.STANDARD],
            "additional_tasks": [task_data(task) for task in tasks if task.status == status.key and task.task_type == Task.TaskType.ADDITIONAL],
        })
    return api_response({"project": project_data(project), "plan": plan_data(plan), "board": board})


@jwt_required
@method_required("POST")
def move_task(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    data = json_body(request)
    task = get_object_or_404(Task, pk=data.get("task_id"), project=project)
    if not TaskPolicyService.can_update(request.user, project, task):
        return api_error("You cannot move this task.", status=403)
    plan = get_object_or_404(Plan, pk=data.get("plan_id"), project=project)
    allowed = [status.key for status in BoardService.active_statuses(project)]
    if data.get("status") not in allowed:
        return api_error("Invalid status.", status=400)
    old_status = task.status
    task.plan = plan
    task.status = data["status"]
    task.order = int(data.get("order", 0))
    task.save()
    ActivityService.log(project, request.user, "Moved task", task=task, detail=f"{old_status} → {task.status} in {plan.name}")
    NotificationService.status_change(task, request.user, old_status, task.status, plan=plan)
    return api_response(task_data(task))


@jwt_required
@method_required("GET")
def project_activity(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    require_view(request.user, project)
    activity = project.activity_logs.select_related("actor", "task")[:50]
    return api_response([activity_data(item) for item in activity])
