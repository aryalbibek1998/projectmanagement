from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q

from .models import ActivityLog, BoardStatus, Comment, Project, ProjectMembership, Task
from .permissions import has_role


class OrganizationService:
    @staticmethod
    def for_user(user):
        if not user.is_authenticated:
            return None
        return getattr(getattr(user, "profile", None), "organization", None)

    @classmethod
    def is_admin(cls, user, organization=None):
        if not user.is_authenticated:
            return False
        if user.is_superuser:
            return True
        organization = organization or cls.for_user(user)
        return bool(organization and organization.owner_id == user.id)

    @classmethod
    def require_admin(cls, user, organization=None):
        if not cls.is_admin(user, organization):
            raise PermissionDenied("Organization superadmin permission is required.")


class ActivityService:
    @staticmethod
    def log(project, actor, action, task=None, detail=""):
        return ActivityLog.objects.create(
            project=project,
            actor=actor,
            action=action,
            task=task,
            detail=detail,
        )


class BoardService:
    @staticmethod
    def active_statuses(project):
        BoardStatus.ensure_defaults(project)
        return project.board_statuses.filter(is_active=True)

    @classmethod
    def choices(cls, project):
        return [(status.key, status.label) for status in cls.active_statuses(project)]

    @staticmethod
    def default_key(project):
        return BoardStatus.default_key(project)

    @classmethod
    def done_keys(cls, projects):
        project_ids = [project.id for project in projects]
        keys = list(
            BoardStatus.objects.filter(
                project_id__in=project_ids,
                is_active=True,
                is_done=True,
            ).values_list("key", flat=True).distinct()
        )
        return keys or [Task.Status.DONE]

    @classmethod
    def done_keys_for_project(cls, project):
        return cls.done_keys([project])


class TaskPolicyService:
    @staticmethod
    def can_update(user, project, task):
        return (
            has_role(user, project, ProjectMembership.Role.EDITOR)
            or task.assignee_id == user.id
            or task.qa_assignee_id == user.id
        )

    @classmethod
    def require_update(cls, user, project, task):
        if not cls.can_update(user, project, task):
            raise PermissionDenied("You can only update assigned or QA tasks.")


class TaskHistoryService:
    @staticmethod
    def events(task, limit=20):
        events = [{
            "kind": "created",
            "actor": task.created_by,
            "label": "created this task",
            "detail": task.title,
            "created_at": task.created_at,
        }]
        events.extend({
            "kind": "comment",
            "actor": comment.author,
            "label": "commented",
            "detail": comment.body,
            "created_at": comment.created_at,
        } for comment in task.comments.all())
        events.extend({
            "kind": "activity",
            "actor": item.actor,
            "label": item.action.lower(),
            "detail": item.detail,
            "created_at": item.created_at,
        } for item in task.activity_logs.all())
        return sorted(events, key=lambda event: event["created_at"], reverse=True)[:limit]


class UserDirectoryService:
    @staticmethod
    def can_manage_user(actor, target_user):
        if actor.is_superuser:
            return True
        actor_org = OrganizationService.for_user(actor)
        target_org = OrganizationService.for_user(target_user)
        if actor_org and actor_org == target_org and OrganizationService.is_admin(actor, actor_org):
            return True
        admin_project_ids = ProjectMembership.objects.filter(
            user=actor,
            role=ProjectMembership.Role.ADMIN,
        ).values_list("project_id", flat=True)
        return target_user.project_memberships.filter(project_id__in=admin_project_ids).exists()

    @staticmethod
    def visible_for_admin(user):
        if user.is_superuser:
            return User.objects.filter(is_active=True, is_superuser=False).prefetch_related("project_memberships__project").order_by("username")

        organization = OrganizationService.for_user(user)
        if organization and OrganizationService.is_admin(user, organization):
            return User.objects.filter(
                is_active=True,
                is_superuser=False,
                profile__organization=organization,
            ).prefetch_related("project_memberships__project").order_by("username")

        admin_project_ids = list(ProjectMembership.objects.filter(
            user=user,
            role=ProjectMembership.Role.ADMIN,
        ).values_list("project_id", flat=True))
        if not admin_project_ids:
            return User.objects.none()
        return User.objects.filter(
            is_active=True,
            is_superuser=False,
            project_memberships__project_id__in=admin_project_ids,
        ).distinct().prefetch_related("project_memberships__project").order_by("username")


class ProjectService:
    @staticmethod
    def visible_for_user(user):
        if user.is_superuser:
            return Project.objects.filter(is_active=True)
        organization = OrganizationService.for_user(user)
        if organization and OrganizationService.is_admin(user, organization):
            return Project.objects.filter(organization=organization, is_active=True)
        return Project.objects.filter(memberships__user=user, is_active=True).distinct()

    @staticmethod
    def prepare_cards(projects):
        prepared = list(projects.annotate(
            task_count=Count("tasks", distinct=True),
            log_count=Count("tasks", filter=Q(tasks__status=Task.Status.LOG), distinct=True),
        ).order_by("name"))
        for project in prepared:
            statuses = list(BoardService.active_statuses(project))
            done_keys = [status.key for status in statuses if status.is_done] or [Task.Status.DONE]
            project.done_count = project.tasks.filter(status__in=done_keys).count()
            project.status_summary = [
                {"label": status.label, "count": project.tasks.filter(status=status.key).count()}
                for status in statuses[:5]
            ]
        return prepared


class DashboardService:
    PROJECT_PREVIEW_LIMIT = 2
    USER_PREVIEW_LIMIT = 5

    def __init__(self, user):
        self.user = user

    def context(self):
        all_projects = ProjectService.prepare_cards(ProjectService.visible_for_user(self.user))
        done_keys = BoardService.done_keys(all_projects)
        dashboard_user_qs = UserDirectoryService.visible_for_admin(self.user)

        return {
            "projects": all_projects[:self.PROJECT_PREVIEW_LIMIT],
            "project_total": len(all_projects),
            "assigned_tasks": self._active_tasks(all_projects, done_keys),
            "dashboard_total": Task.objects.filter(project__in=all_projects).count(),
            "dashboard_status_rows": self._status_rows(all_projects),
            "dashboard_users": dashboard_user_qs[:self.USER_PREVIEW_LIMIT],
            "dashboard_user_total": dashboard_user_qs.count(),
        }

    def _active_tasks(self, projects, done_keys):
        return Task.objects.filter(
            Q(assignee=self.user) | Q(qa_assignee=self.user),
            project__in=projects,
        ).exclude(status__in=done_keys).select_related("project", "plan")[:10]

    @staticmethod
    def _status_rows(projects):
        rows = [{
            "label": "Task Log",
            "count": Task.objects.filter(project__in=projects, status=Task.Status.LOG).count(),
        }]
        seen = set()
        for status in BoardStatus.objects.filter(project__in=projects, is_active=True).order_by("order", "label"):
            if status.key in seen:
                continue
            seen.add(status.key)
            rows.append({
                "label": status.label,
                "count": Task.objects.filter(project__in=projects, status=status.key).count(),
            })
        return rows


class PlanTransferService:
    def __init__(self, source_plan, destination_plan, statuses):
        self.source_plan = source_plan
        self.destination_plan = destination_plan
        self.statuses = statuses

    def transfer(self):
        with transaction.atomic():
            copied_count = 0
            tasks = self.source_plan.tasks.filter(
                parent__isnull=True,
                status__in=self.statuses,
            ).prefetch_related("comments", "subtasks__comments")
            for task in tasks:
                self._copy_task(task)
                copied_count += 1
        return copied_count

    def _copy_task(self, task, parent=None):
        copied = Task.objects.create(
            project=task.project,
            plan=self.destination_plan,
            parent=parent,
            title=task.title,
            description=task.description,
            task_type=task.task_type,
            status=task.status,
            priority=task.priority,
            assignee=task.assignee,
            qa_assignee=task.qa_assignee,
            estimated_minutes=task.estimated_minutes,
            assignee_actual_minutes=task.assignee_actual_minutes,
            qa_actual_minutes=task.qa_actual_minutes,
            actual_minutes=task.actual_minutes,
            due_date=task.due_date,
            order=task.order,
            created_by=task.created_by,
        )
        Comment.objects.bulk_create([
            Comment(task=copied, author=comment.author, body=comment.body)
            for comment in task.comments.all()
        ])
        for subtask in task.subtasks.all():
            self._copy_task(subtask, parent=copied)
        return copied
