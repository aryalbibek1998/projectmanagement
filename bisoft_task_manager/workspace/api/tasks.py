from django.shortcuts import get_object_or_404

from workspace.forms import CommentForm, TaskForm
from workspace.models import Project, ProjectMembership, Task
from workspace.notifications import NotificationService
from workspace.permissions import has_role, require_editor, require_view
from workspace.services import ActivityService, BoardService, TaskHistoryService, TaskPolicyService

from .serializers import comment_data, history_event_data, task_data
from .utils import api_error, api_response, json_body, jwt_required, method_required


@jwt_required
@method_required("GET")
def task_list(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    require_view(request.user, project)
    tasks = project.tasks.select_related("plan", "assignee", "qa_assignee", "created_by").order_by("-created_at")
    return api_response([task_data(task) for task in tasks])


@jwt_required
@method_required("POST")
def task_create(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    require_editor(request.user, project)
    data = json_body(request)
    form = TaskForm(data, project=project, user=request.user, can_manage_task=True)
    if not form.is_valid():
        return api_error(form.errors, status=400)
    task = form.save(commit=False)
    task.project = project
    task.created_by = request.user
    if task.plan_id and task.status == Task.Status.LOG:
        task.status = BoardService.default_key(project)
    task.save()
    ActivityService.log(project, request.user, "Created task", task=task, detail=task.title)
    NotificationService.assignment_changes(task, request.user)
    return api_response(task_data(task), status=201)


@jwt_required
@method_required("GET")
def task_detail(request, project_id, task_id):
    project = get_object_or_404(Project, pk=project_id)
    require_view(request.user, project)
    task = get_object_or_404(
        Task.objects.select_related("plan", "assignee", "qa_assignee", "created_by").prefetch_related("comments__author", "subtasks"),
        pk=task_id,
        project=project,
    )
    return api_response({
        "task": task_data(task, include_children=True),
        "history": [history_event_data(item) for item in TaskHistoryService.events(task)],
        "can_update": TaskPolicyService.can_update(request.user, project, task),
        "can_admin": has_role(request.user, project, ProjectMembership.Role.ADMIN),
    })


@jwt_required
@method_required("PATCH")
def task_update(request, project_id, task_id):
    project = get_object_or_404(Project, pk=project_id)
    task = get_object_or_404(Task, pk=task_id, project=project)
    TaskPolicyService.require_update(request.user, project, task)
    old_status = task.status
    old_assignee_id = task.assignee_id
    old_qa_assignee_id = task.qa_assignee_id
    form = TaskForm(json_body(request), instance=task, project=project, current_task=task, user=request.user, can_manage_task=has_role(request.user, project, ProjectMembership.Role.EDITOR))
    if not form.is_valid():
        return api_error(form.errors, status=400)
    task = form.save()
    ActivityService.log(project, request.user, "Updated task", task=task)
    NotificationService.assignment_changes(task, request.user, old_assignee_id, old_qa_assignee_id)
    NotificationService.status_change(task, request.user, old_status, task.status)
    return api_response(task_data(task))


@jwt_required
@method_required("POST")
def task_comment(request, project_id, task_id):
    project = get_object_or_404(Project, pk=project_id)
    require_view(request.user, project)
    task = get_object_or_404(Task, pk=task_id, project=project)
    form = CommentForm(json_body(request))
    if not form.is_valid():
        return api_error(form.errors, status=400)
    comment = form.save(commit=False)
    comment.task = task
    comment.author = request.user
    comment.save()
    ActivityService.log(project, request.user, "Commented on task", task=task)
    NotificationService.comment(task, request.user, comment)
    return api_response(comment_data(comment), status=201)
