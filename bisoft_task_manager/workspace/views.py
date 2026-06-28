import json
from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.core.exceptions import PermissionDenied

from .forms import (
    AdminPasswordResetForm, BoardStatusForm, CommentForm, ExistingMemberForm, NewProjectUserForm,
    OrganizationRegistrationForm, PlanForm, PlanMemberReportForm, PlanTransferForm, ProjectForm, RememberMeAuthenticationForm,
    StyledPasswordChangeForm, TaskForm, TransferTaskForm, UserProfileForm,
)
from .models import BoardStatus, Plan, PlanMemberReport, Project, ProjectMembership, Task, UserProfile
from .notifications import NotificationService
from .permissions import (
    has_role, require_editor, require_project_admin, require_view,
)
from .services import (
    ActivityService, BoardService, DashboardService, PlanTransferService,
    OrganizationService, ProjectService, TaskHistoryService, TaskPolicyService, UserDirectoryService,
)


class RememberMeLoginView(LoginView):
    authentication_form = RememberMeAuthenticationForm
    template_name = "registration/login.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        if form.cleaned_data.get("remember_me"):
            self.request.session.set_expiry(60 * 60 * 24 * 30)
        else:
            self.request.session.set_expiry(0)
        return response


def organization_register(request):
    form = OrganizationRegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        organization, user = form.save()
        auth_login(request, user)
        messages.success(request, f"{organization.name} registered. You are the organization superadmin.")
        return redirect("dashboard")
    return render(request, "registration/organization_register.html", {"form": form})


@login_required
def profile_edit(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    form = UserProfileForm(request.POST or None, request.FILES or None, instance=request.user, profile=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile updated.")
        return redirect("profile_edit")
    return render(request, "workspace/profile_form.html", {
        "form": form,
        "profile": profile,
        "title": "Edit Profile",
    })


@login_required
def password_change(request):
    form = StyledPasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.must_change_password = False
        profile.save(update_fields=["must_change_password"])
        update_session_auth_hash(request, user)
        messages.success(request, "Password changed successfully.")
        return redirect("dashboard")
    return render(request, "workspace/password_form.html", {
        "form": form,
        "title": "Change Password",
        "subtitle": "Update your login password. Your username cannot be changed.",
        "submit_label": "Change Password",
    })


@login_required
def force_password_change(request):
    form = StyledPasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.must_change_password = False
        profile.save(update_fields=["must_change_password"])
        update_session_auth_hash(request, user)
        messages.success(request, "Password changed. You can continue now.")
        return redirect("dashboard")
    return render(request, "workspace/password_form.html", {
        "form": form,
        "title": "Password Change Required",
        "subtitle": "An admin reset your password. Please set a new password before continuing.",
        "submit_label": "Save New Password",
        "is_required": True,
    })


@login_required
def notifications(request):
    items = request.user.notifications.select_related("actor", "project", "task")[:80]
    if request.method == "POST":
        request.user.notifications.filter(is_read=False).update(is_read=True)
        messages.success(request, "All notifications marked as read.")
        return redirect(request.META.get("HTTP_REFERER") or "dashboard")
    return render(request, "workspace/notifications.html", {"notifications": items})


@login_required
@require_POST
def notification_read(request, notification_id):
    notification = get_object_or_404(request.user.notifications.select_related("task"), pk=notification_id)
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=["is_read"])
    if notification.task_id:
        return redirect(notification.task)
    return redirect("notifications")


@login_required
def dashboard(request):
    return render(request, "workspace/dashboard.html", DashboardService(request.user).context())


@login_required
def projects_list(request):
    projects = ProjectService.prepare_cards(ProjectService.visible_for_user(request.user))
    return render(request, "workspace/projects.html", {
        "projects": projects,
        "project_total": len(projects),
    })


@login_required
def users_list(request):
    users = UserDirectoryService.visible_for_admin(request.user)
    if not users.exists() and not request.user.is_superuser:
        raise PermissionDenied("You cannot view user list.")
    return render(request, "workspace/users.html", {
        "accounts": users,
        "user_total": users.count(),
    })


@login_required
def project_create(request):
    OrganizationService.require_admin(request.user)
    organization = OrganizationService.for_user(request.user)
    form = ProjectForm(request.POST or None, initial={"owner": request.user}, user=request.user)
    if request.method == "POST" and form.is_valid():
        project = form.save(commit=False)
        project.organization = organization
        project.save()
        ProjectMembership.objects.get_or_create(project=project, user=project.owner, defaults={"role": ProjectMembership.Role.ADMIN})
        messages.success(request, "Project created successfully.")
        return redirect(project)
    return render(request, "workspace/form.html", {"form": form, "title": "Create Project", "submit_label": "Create Project"})


@login_required
def project_detail(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    require_view(request.user, project)
    statuses = list(BoardService.active_statuses(project))
    done_keys = [status.key for status in statuses if status.is_done] or [Task.Status.DONE]
    plans = list(project.plans.annotate(
        total_tasks=Count("tasks"),
        done_tasks=Count("tasks", filter=Q(tasks__status__in=done_keys)),
    ).order_by("-sequence", "-created_at"))
    for plan in plans:
        plan.status_summary = [
            {"label": status.label, "count": plan.tasks.filter(status=status.key).count()}
            for status in statuses[:4]
        ]
    stats = project.tasks.aggregate(
        total=Count("id"),
        log=Count("id", filter=Q(plan__isnull=True)),
        done=Count("id", filter=Q(status__in=done_keys)),
        estimated=Sum("estimated_minutes"),
        actual=Sum("actual_minutes"),
    )
    recent = project.activity_logs.select_related("actor", "task").filter(task__isnull=False).exclude(actor__is_superuser=True)
    if not request.user.is_superuser:
        recent = recent.filter(Q(task__assignee=request.user) | Q(task__qa_assignee=request.user))
    recent = recent[:12]
    role = "SUPER" if request.user.is_superuser else project.memberships.filter(user=request.user).values_list("role", flat=True).first()
    return render(request, "workspace/project_detail.html", {
        "project": project, "plans": plans, "stats": stats, "recent_activity": recent, "role": role,
        "can_edit": has_role(request.user, project, ProjectMembership.Role.EDITOR),
        "can_admin": has_role(request.user, project, ProjectMembership.Role.ADMIN),
    })


@login_required
def plan_create(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    require_project_admin(request.user, project)
    initial = {"sequence": (project.plans.order_by("-sequence").values_list("sequence", flat=True).first() or 0) + 1}
    form = PlanForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        plan = form.save(commit=False)
        plan.project = project
        plan.save()
        ActivityService.log(project, request.user, "Created plan", detail=plan.name)
        messages.success(request, f"{plan.name} created.")
        return redirect(plan)
    return render(request, "workspace/form.html", {"form": form, "project": project, "title": "Create Plan", "submit_label": "Create Plan"})


@login_required
@require_POST
def plan_delete(request, project_id, plan_id):
    project = get_object_or_404(Project, pk=project_id)
    require_project_admin(request.user, project)
    plan = get_object_or_404(Plan, pk=plan_id, project=project)
    name = plan.name
    with transaction.atomic():
        for task in plan.tasks.all():
            task.plan = None
            task.status = Task.Status.LOG
            task.save()
        plan.delete()
    ActivityService.log(project, request.user, "Deleted plan", detail=f"{name}; tasks returned to Task Log")
    messages.success(request, f"{name} deleted. Its tasks were returned to Task Log.")
    return redirect("project_detail", project_id=project.id)


@login_required
@require_POST
def plan_complete(request, project_id, plan_id):
    project = get_object_or_404(Project, pk=project_id)
    require_project_admin(request.user, project)
    plan = get_object_or_404(Plan, pk=plan_id, project=project)
    plan.is_closed = True
    plan.save(update_fields=["is_closed"])
    ActivityService.log(project, request.user, "Completed plan", detail=plan.name)
    messages.success(request, f"{plan.name} marked complete.")
    return redirect("plan_report", project_id=project.id, plan_id=plan.id)


@login_required
def plan_transfer(request, project_id, plan_id):
    project = get_object_or_404(Project, pk=project_id)
    require_project_admin(request.user, project)
    plan = get_object_or_404(Plan, pk=plan_id, project=project)
    BoardStatus.ensure_defaults(project)
    form = PlanTransferForm(request.POST or None, project=project, current_plan=plan)
    if request.method == "POST" and form.is_valid():
        destination_plan = form.cleaned_data["destination_plan"]
        selected_statuses = form.cleaned_data["statuses"]
        copied_count = PlanTransferService(plan, destination_plan, selected_statuses).transfer()
        ActivityService.log(project, request.user, "Transferred plan tasks", detail=f"{plan.name} → {destination_plan.name}; {copied_count} parent tasks")
        messages.success(request, f"{copied_count} parent tasks transferred to {destination_plan.name}.")
        return redirect("board", project_id=project.id, plan_id=destination_plan.id)
    return render(request, "workspace/form.html", {
        "form": form,
        "project": project,
        "plan": plan,
        "title": f"Transfer Plan: {plan.name}",
        "submit_label": "Transfer Tasks",
    })


@login_required
def plan_report(request, project_id, plan_id):
    project = get_object_or_404(Project, pk=project_id)
    require_view(request.user, project)
    plan = get_object_or_404(Plan, pk=plan_id, project=project)
    statuses = list(BoardService.active_statuses(project))
    done_keys = [status.key for status in statuses if status.is_done] or [Task.Status.DONE]
    own_report, _ = PlanMemberReport.objects.get_or_create(plan=plan, user=request.user)
    form = PlanMemberReportForm(request.POST or None, instance=own_report)
    if request.method == "POST" and form.is_valid():
        report = form.save(commit=False)
        report.plan = plan
        report.user = request.user
        report.save()
        ActivityService.log(project, request.user, "Updated plan report", detail=plan.name)
        messages.success(request, "Your plan comment updated.")
        return redirect("plan_report", project_id=project.id, plan_id=plan.id)

    tasks = plan.tasks.select_related("assignee", "qa_assignee", "created_by")
    totals = tasks.aggregate(
        total_tasks=Count("id"),
        done_tasks=Count("id", filter=Q(status__in=done_keys)),
        estimated_minutes=Sum("estimated_minutes"),
        assignee_minutes=Sum("assignee_actual_minutes"),
        qa_minutes=Sum("qa_actual_minutes"),
        actual_minutes=Sum("actual_minutes"),
    )
    reports = {report.user_id: report for report in plan.member_reports.select_related("user")}
    member_rows = []
    total_leave_days = 0
    for membership in project.memberships.select_related("user"):
        user = membership.user
        assigned = tasks.filter(assignee=user).aggregate(
            count=Count("id"),
            minutes=Sum("assignee_actual_minutes"),
        )
        qa = tasks.filter(qa_assignee=user).aggregate(
            count=Count("id"),
            minutes=Sum("qa_actual_minutes"),
        )
        report = reports.get(user.id)
        leave_days = report.leave_days if report else 0
        total_leave_days += leave_days
        assignee_minutes = assigned["minutes"] or 0
        qa_minutes = qa["minutes"] or 0
        member_rows.append({
            "user": user,
            "role": membership.get_role_display(),
            "assigned_count": assigned["count"] or 0,
            "qa_count": qa["count"] or 0,
            "assignee_hours": round(assignee_minutes / 60, 2),
            "qa_hours": round(qa_minutes / 60, 2),
            "total_hours": round((assignee_minutes + qa_minutes) / 60, 2),
            "leave_days": leave_days,
            "report": report,
        })
    return render(request, "workspace/plan_report.html", {
        "project": project,
        "plan": plan,
        "form": form,
        "member_rows": member_rows,
        "totals": totals,
        "total_leave_days": total_leave_days,
        "assignee_hours": round((totals["assignee_minutes"] or 0) / 60, 2),
        "qa_hours": round((totals["qa_minutes"] or 0) / 60, 2),
        "total_hours": round((totals["actual_minutes"] or 0) / 60, 2),
        "can_admin": has_role(request.user, project, ProjectMembership.Role.ADMIN),
    })


@login_required
def task_log(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    require_view(request.user, project)
    tasks = project.tasks.filter(plan__isnull=True, parent__isnull=True).select_related("assignee", "created_by")
    plans = project.plans.filter(is_closed=False)
    return render(request, "workspace/task_log.html", {
        "project": project, "tasks": tasks, "plans": plans,
        "can_edit": has_role(request.user, project, ProjectMembership.Role.EDITOR),
    })


@login_required
def board(request, project_id, plan_id):
    project = get_object_or_404(Project, pk=project_id)
    require_view(request.user, project)
    plan = get_object_or_404(Plan, pk=plan_id, project=project)
    assignee_id = request.GET.get("assignee") or ""
    search_query = (request.GET.get("q") or "").strip()
    top_tasks = plan.tasks.filter(parent__isnull=True).select_related(
        "assignee", "qa_assignee", "created_by"
    ).prefetch_related("comments__author", "activity_logs__actor")
    if assignee_id == "unassigned":
        top_tasks = top_tasks.filter(assignee__isnull=True)
    elif assignee_id.isdigit():
        top_tasks = top_tasks.filter(assignee_id=assignee_id)
    if search_query:
        top_tasks = top_tasks.filter(
            Q(title__icontains=search_query)
            | Q(description__icontains=search_query)
            | Q(assignee__username__icontains=search_query)
            | Q(assignee__first_name__icontains=search_query)
            | Q(assignee__last_name__icontains=search_query)
            | Q(qa_assignee__username__icontains=search_query)
            | Q(qa_assignee__first_name__icontains=search_query)
            | Q(qa_assignee__last_name__icontains=search_query)
        )
    assignees = User.objects.filter(
        id__in=project.memberships.values_list("user_id", flat=True),
        is_active=True,
    ).order_by("first_name", "username")
    top_tasks = list(top_tasks)
    for task in top_tasks:
        task.board_history_events = TaskHistoryService.events(task, limit=8)

    grouped = {}
    statuses = BoardService.choices(project)
    for task_type in [Task.TaskType.STANDARD, Task.TaskType.ADDITIONAL]:
        grouped[task_type] = {}
        for status, label in statuses:
            grouped[task_type][status] = [
                task for task in top_tasks
                if task.task_type == task_type and task.status == status
            ]
    can_manage_board = has_role(request.user, project, ProjectMembership.Role.EDITOR)
    can_move_any_displayed = can_manage_board or any(
        task.assignee_id == request.user.id or task.qa_assignee_id == request.user.id
        for task in top_tasks
    )
    return render(request, "workspace/board.html", {
        "project": project, "plan": plan, "grouped": grouped,
        "assignees": assignees,
        "current_assignee": assignee_id,
        "search_query": search_query,
        "status_labels": dict(statuses),
        "type_labels": dict(Task.TaskType.choices),
        "can_edit": can_manage_board,
        "can_move_any_displayed": can_move_any_displayed,
        "can_admin": has_role(request.user, project, ProjectMembership.Role.ADMIN),
    })


@login_required
def task_create(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    require_editor(request.user, project)
    initial = {}
    if request.GET.get("plan"):
        initial["plan"] = request.GET.get("plan")
        initial["status"] = BoardService.default_key(project)
    if request.GET.get("task_type") in dict(Task.TaskType.choices):
        initial["task_type"] = request.GET.get("task_type")
    requested_status = request.GET.get("status")
    if requested_status and requested_status in [value for value, _label in BoardService.choices(project)]:
        initial["status"] = requested_status
    if request.GET.get("parent"):
        initial["parent"] = request.GET.get("parent")
    form = TaskForm(request.POST or None, project=project, initial=initial, user=request.user, can_manage_task=True)
    if request.method == "POST" and form.is_valid():
        task = form.save(commit=False)
        task.project = project
        task.created_by = request.user
        task.save()
        ActivityService.log(project, request.user, "Created task", task=task, detail=task.title)
        NotificationService.assignment_changes(task, request.user)
        messages.success(request, "Task created.")
        return redirect(task)
    return render(request, "workspace/task_form.html", {"form": form, "project": project, "title": "Create Task"})


@login_required
def task_edit(request, project_id, task_id):
    project = get_object_or_404(Project, pk=project_id)
    task = get_object_or_404(Task, pk=task_id, project=project)
    TaskPolicyService.require_update(request.user, project, task)
    can_manage_task = has_role(request.user, project, ProjectMembership.Role.EDITOR)
    old_plan = task.plan_id
    old_status = task.status
    old_assignee_id = task.assignee_id
    old_qa_assignee_id = task.qa_assignee_id
    old_assignee_minutes = task.assignee_actual_minutes
    old_qa_minutes = task.qa_actual_minutes
    form = TaskForm(
        request.POST or None,
        instance=task,
        project=project,
        current_task=task,
        user=request.user,
        can_manage_task=can_manage_task,
    )
    if request.method == "POST" and form.is_valid():
        task = form.save()
        detail = []
        if old_plan != task.plan_id:
            detail.append("plan changed")
        if old_status != task.status:
            detail.append(f"status {old_status} → {task.status}")
        if old_assignee_minutes != task.assignee_actual_minutes:
            detail.append(f"assignee time {old_assignee_minutes} → {task.assignee_actual_minutes} min")
        if old_qa_minutes != task.qa_actual_minutes:
            detail.append(f"QA time {old_qa_minutes} → {task.qa_actual_minutes} min")
        ActivityService.log(project, request.user, "Updated task", task=task, detail=", ".join(detail))
        NotificationService.assignment_changes(task, request.user, old_assignee_id, old_qa_assignee_id)
        NotificationService.status_change(task, request.user, old_status, task.status)
        messages.success(request, "Task updated.")
        return redirect(task)
    return render(request, "workspace/task_form.html", {"form": form, "project": project, "task": task, "title": "Edit Task"})


@login_required
def task_detail(request, project_id, task_id):
    project = get_object_or_404(Project, pk=project_id)
    require_view(request.user, project)
    task = get_object_or_404(Task.objects.select_related("plan", "assignee", "qa_assignee", "created_by", "parent"), pk=task_id, project=project)
    form = CommentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        comment = form.save(commit=False)
        comment.task = task
        comment.author = request.user
        comment.save()
        ActivityService.log(project, request.user, "Commented on task", task=task)
        NotificationService.comment(task, request.user, comment)
        messages.success(request, "Comment added.")
        return redirect(task)
    return render(request, "workspace/task_detail.html", {
        "project": project, "task": task, "comment_form": form,
        "history_events": TaskHistoryService.events(task),
        "can_update_task": TaskPolicyService.can_update(request.user, project, task),
        "can_edit": has_role(request.user, project, ProjectMembership.Role.EDITOR),
        "can_admin": has_role(request.user, project, ProjectMembership.Role.ADMIN),
    })


@login_required
@require_POST
def task_delete(request, project_id, task_id):
    project = get_object_or_404(Project, pk=project_id)
    require_project_admin(request.user, project)
    task = get_object_or_404(Task, pk=task_id, project=project)
    title = task.title
    task.delete()
    ActivityService.log(project, request.user, "Deleted task", detail=title)
    messages.success(request, "Task deleted.")
    return redirect("task_log", project_id=project.id)


@login_required
@require_POST
def task_pull(request, project_id, task_id):
    project = get_object_or_404(Project, pk=project_id)
    require_editor(request.user, project)
    task = get_object_or_404(Task, pk=task_id, project=project, plan__isnull=True)
    plan = get_object_or_404(Plan, pk=request.POST.get("plan_id"), project=project, is_closed=False)
    task.plan = plan
    task.status = BoardService.default_key(project)
    task.order = plan.tasks.filter(status=task.status).count()
    task.save()
    for subtask in task.subtasks.all():
        subtask.plan = plan
        subtask.status = task.status
        subtask.save()
    ActivityService.log(project, request.user, "Pulled task into plan", task=task, detail=plan.name)
    messages.success(request, f"Task moved to {plan.name}.")
    return redirect("board", project_id=project.id, plan_id=plan.id)


@login_required
def task_transfer(request, project_id, task_id):
    project = get_object_or_404(Project, pk=project_id)
    task = get_object_or_404(Task, pk=task_id, project=project)
    # Moving between plans in the same project requires Editor. Cross-project requires Admin in both projects.
    require_editor(request.user, project)
    form = TransferTaskForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        destination_project = form.cleaned_data["destination_project"]
        destination_plan = form.cleaned_data["destination_plan"]
        if destination_project.id != project.id:
            require_project_admin(request.user, project)
            require_project_admin(request.user, destination_project)
        old_project = project
        with transaction.atomic():
            task.project = destination_project
            task.plan = destination_plan
            task.status = BoardService.default_key(destination_project) if destination_plan else Task.Status.LOG
            if task.assignee and not destination_project.memberships.filter(user=task.assignee).exists():
                task.assignee = None
            if task.qa_assignee and not destination_project.memberships.filter(user=task.qa_assignee).exists():
                task.qa_assignee = None
            task.parent = None
            task.save()
            for subtask in task.subtasks.all():
                subtask.project = destination_project
                subtask.plan = destination_plan
                subtask.status = task.status
                if subtask.assignee and not destination_project.memberships.filter(user=subtask.assignee).exists():
                    subtask.assignee = None
                if subtask.qa_assignee and not destination_project.memberships.filter(user=subtask.qa_assignee).exists():
                    subtask.qa_assignee = None
                subtask.save()
        ActivityService.log(old_project, request.user, "Transferred task out", detail=f"{task.title} → {destination_project.key}")
        ActivityService.log(destination_project, request.user, "Received transferred task", task=task, detail=f"From {old_project.key}")
        messages.success(request, f"Task transferred to {destination_project.name}.")
        return redirect(task)
    return render(request, "workspace/form.html", {
        "form": form, "project": project, "task": task, "title": f"Transfer: {task.title}", "submit_label": "Transfer Task",
    })


@login_required
@require_POST
def task_move_api(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    try:
        payload = json.loads(request.body or "{}")
        task = get_object_or_404(Task, pk=payload.get("task_id"), project=project)
        TaskPolicyService.require_update(request.user, project, task)
        can_manage_task = has_role(request.user, project, ProjectMembership.Role.EDITOR)
        plan = get_object_or_404(Plan, pk=payload.get("plan_id"), project=project)
        status = payload.get("status")
        allowed_statuses = [value for value, label in BoardService.choices(project)]
        if status not in allowed_statuses:
            return JsonResponse({"ok": False, "error": "Invalid status"}, status=400)
        old_status = task.status
        task.plan = plan
        task.status = status
        task.order = int(payload.get("order", 0))
        task.save()
        if can_manage_task:
            ordered_ids = payload.get("ordered_ids", [])
            for index, item_id in enumerate(ordered_ids):
                Task.objects.filter(pk=item_id, project=project, plan=plan, task_type=task.task_type).update(status=status, order=index)
        ActivityService.log(project, request.user, "Moved task", task=task, detail=f"{old_status} → {status} in {plan.name}")
        NotificationService.status_change(task, request.user, old_status, status, plan=plan)
        return JsonResponse({"ok": True})
    except PermissionError:
        return JsonResponse({"ok": False, "error": "Permission denied"}, status=403)
    except Exception as exc:
        if exc.__class__.__name__ == "PermissionDenied":
            return JsonResponse({"ok": False, "error": "Permission denied"}, status=403)
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)


@login_required
def project_members(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    require_project_admin(request.user, project)
    existing_form = ExistingMemberForm(prefix="existing", project=project)
    new_form = NewProjectUserForm(prefix="new", organization=project.organization)

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "existing":
            existing_form = ExistingMemberForm(request.POST, prefix="existing", project=project)
            if existing_form.is_valid():
                ProjectMembership.objects.create(project=project, user=existing_form.cleaned_data["user"], role=existing_form.cleaned_data["role"])
                ActivityService.log(project, request.user, "Added project user", detail=existing_form.cleaned_data["user"].username)
                messages.success(request, "Existing user added to this project.")
                return redirect("project_members", project_id=project.id)
        elif action == "new":
            new_form = NewProjectUserForm(request.POST, request.FILES, prefix="new", organization=project.organization)
            if new_form.is_valid():
                user = new_form.save()
                ProjectMembership.objects.create(project=project, user=user, role=new_form.cleaned_data["role"])
                ActivityService.log(project, request.user, "Created project user", detail=user.username)
                messages.success(request, "New user login created and added to this project.")
                return redirect("project_members", project_id=project.id)

    return render(request, "workspace/members.html", {
        "project": project, "memberships": project.memberships.select_related("user"),
        "existing_form": existing_form, "new_form": new_form,
    })


@login_required
def project_statuses(request, project_id):
    project = get_object_or_404(Project, pk=project_id)
    require_project_admin(request.user, project)
    BoardStatus.ensure_defaults(project)
    create_form = BoardStatusForm(project=project, prefix="create")
    edit_forms = [(status, BoardStatusForm(instance=status, project=project, prefix=f"status-{status.id}")) for status in project.board_statuses.all()]

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create":
            create_form = BoardStatusForm(request.POST, project=project, prefix="create")
            if create_form.is_valid():
                status = create_form.save(commit=False)
                status.project = project
                status.is_active = True
                status.save()
                ActivityService.log(project, request.user, "Created board status", detail=status.label)
                messages.success(request, f"{status.label} added to the board.")
                return redirect("project_statuses", project_id=project.id)
        elif action == "update":
            status = get_object_or_404(BoardStatus, pk=request.POST.get("status_id"), project=project)
            form = BoardStatusForm(request.POST, instance=status, project=project, prefix=f"status-{status.id}")
            if form.is_valid():
                form.save()
                ActivityService.log(project, request.user, "Updated board status", detail=status.label)
                messages.success(request, f"{status.label} updated.")
                return redirect("project_statuses", project_id=project.id)
            edit_forms = [(item, form if item.id == status.id else BoardStatusForm(instance=item, project=project, prefix=f"status-{item.id}")) for item in project.board_statuses.all()]

    return render(request, "workspace/board_statuses.html", {
        "project": project,
        "create_form": create_form,
        "edit_forms": edit_forms,
    })


@login_required
def member_password_reset(request, project_id, membership_id):
    project = get_object_or_404(Project, pk=project_id)
    require_project_admin(request.user, project)
    membership = get_object_or_404(ProjectMembership.objects.select_related("user"), pk=membership_id, project=project)
    target_user = membership.user
    return redirect("user_password_reset", user_id=target_user.id)


@login_required
def user_password_reset(request, user_id):
    target_user = get_object_or_404(User, pk=user_id, is_active=True)
    if not UserDirectoryService.can_manage_user(request.user, target_user):
        raise PermissionDenied("You cannot reset this user password.")
    if target_user == request.user:
        messages.error(request, "Use Change Password to update your own password.")
        return redirect("password_change")

    form = AdminPasswordResetForm(target_user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        profile, _ = UserProfile.objects.get_or_create(user=target_user)
        profile.must_change_password = True
        profile.save(update_fields=["must_change_password"])
        if not request.user.is_superuser:
            admin_project_ids = ProjectMembership.objects.filter(
                user=request.user,
                role=ProjectMembership.Role.ADMIN,
            ).values_list("project_id", flat=True)
            admin_project = Project.objects.filter(
                id__in=admin_project_ids,
                memberships__user=target_user,
            ).first()
            if admin_project:
                ActivityService.log(admin_project, request.user, "Reset user password", detail=target_user.username)
        messages.success(request, f"Password reset for {target_user.username}. They must change it on next login.")
        return redirect("dashboard")
    return render(request, "workspace/password_form.html", {
        "form": form,
        "title": f"Reset Password: {target_user.get_full_name() or target_user.username}",
        "subtitle": "Set a temporary password. The user must change it after the next login.",
        "submit_label": "Reset Password",
    })


@login_required
@require_POST
def member_remove(request, project_id, membership_id):
    project = get_object_or_404(Project, pk=project_id)
    require_project_admin(request.user, project)
    membership = get_object_or_404(ProjectMembership, pk=membership_id, project=project)
    if membership.user_id == project.owner_id:
        messages.error(request, "The project owner cannot be removed.")
    elif membership.user_id == request.user.id and not request.user.is_superuser:
        messages.error(request, "You cannot remove your own Project Admin access.")
    else:
        username = membership.user.username
        membership.delete()
        ActivityService.log(project, request.user, "Removed project user", detail=username)
        messages.success(request, f"{username} removed from the project.")
    return redirect("project_members", project_id=project.id)
