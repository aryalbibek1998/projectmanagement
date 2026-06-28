from django.contrib.auth.models import User

from workspace.models import ActivityLog, BoardStatus, Comment, Notification, Plan, Project, ProjectMembership, Task


def user_data(user):
    if not user:
        return None
    return {
        "id": user.id,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "full_name": user.get_full_name() or user.username,
        "email": user.email,
        "is_superuser": user.is_superuser,
    }


def membership_data(membership):
    return {
        "id": membership.id,
        "project_id": membership.project_id,
        "user": user_data(membership.user),
        "role": membership.role,
        "role_label": membership.get_role_display(),
    }


def project_data(project):
    return {
        "id": project.id,
        "name": project.name,
        "key": project.key,
        "description": project.description,
        "owner": user_data(project.owner),
        "is_active": project.is_active,
        "created_at": project.created_at.isoformat(),
        "updated_at": project.updated_at.isoformat(),
    }


def plan_data(plan):
    return {
        "id": plan.id,
        "project_id": plan.project_id,
        "name": plan.name,
        "sequence": plan.sequence,
        "goal": plan.goal,
        "start_date": plan.start_date.isoformat() if plan.start_date else None,
        "end_date": plan.end_date.isoformat() if plan.end_date else None,
        "is_closed": plan.is_closed,
        "created_at": plan.created_at.isoformat(),
    }


def status_data(status):
    return {
        "id": status.id,
        "key": status.key,
        "label": status.label,
        "order": status.order,
        "is_done": status.is_done,
        "is_active": status.is_active,
    }


def task_data(task, include_children=False):
    payload = {
        "id": task.id,
        "project_id": task.project_id,
        "plan_id": task.plan_id,
        "parent_id": task.parent_id,
        "title": task.title,
        "description": task.description,
        "task_type": task.task_type,
        "task_type_label": task.get_task_type_display(),
        "status": task.status,
        "status_label": task.get_status_display(),
        "priority": task.priority,
        "priority_label": task.get_priority_display(),
        "assignee": user_data(task.assignee),
        "qa_assignee": user_data(task.qa_assignee),
        "estimated_minutes": task.estimated_minutes,
        "assignee_actual_minutes": task.assignee_actual_minutes,
        "qa_actual_minutes": task.qa_actual_minutes,
        "actual_minutes": task.actual_minutes,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "order": task.order,
        "created_by": user_data(task.created_by),
        "created_at": task.created_at.isoformat(),
        "updated_at": task.updated_at.isoformat(),
    }
    if include_children:
        payload["subtasks"] = [task_data(item) for item in task.subtasks.all()]
        payload["comments"] = [comment_data(item) for item in task.comments.all()]
    return payload


def comment_data(comment):
    return {
        "id": comment.id,
        "task_id": comment.task_id,
        "author": user_data(comment.author),
        "body": comment.body,
        "created_at": comment.created_at.isoformat(),
    }


def activity_data(activity):
    return {
        "id": activity.id,
        "project_id": activity.project_id,
        "task_id": activity.task_id,
        "actor": user_data(activity.actor),
        "action": activity.action,
        "detail": activity.detail,
        "created_at": activity.created_at.isoformat(),
    }


def history_event_data(event):
    return {
        "kind": event.get("kind"),
        "actor": user_data(event.get("actor")),
        "label": event.get("label"),
        "detail": event.get("detail"),
        "created_at": event["created_at"].isoformat() if event.get("created_at") else None,
    }


def notification_data(notification):
    return {
        "id": notification.id,
        "project_id": notification.project_id,
        "task_id": notification.task_id,
        "actor": user_data(notification.actor),
        "kind": notification.kind,
        "kind_label": notification.get_kind_display(),
        "title": notification.title,
        "body": notification.body,
        "is_read": notification.is_read,
        "created_at": notification.created_at.isoformat(),
    }
