from .models import Notification


class NotificationService:
    @staticmethod
    def create(recipient, actor, project, kind, title, body="", task=None):
        if not recipient or (actor and recipient.id == actor.id):
            return None
        return Notification.objects.create(
            recipient=recipient,
            actor=actor,
            project=project,
            task=task,
            kind=kind,
            title=title,
            body=body,
        )

    @classmethod
    def for_task(cls, task, actor, kind, title, body="", include_creator=False):
        recipients = {}
        if task.assignee_id:
            recipients[task.assignee_id] = task.assignee
        if task.qa_assignee_id:
            recipients[task.qa_assignee_id] = task.qa_assignee
        if include_creator and task.created_by_id:
            recipients[task.created_by_id] = task.created_by

        created = []
        for recipient in recipients.values():
            item = cls.create(
                recipient=recipient,
                actor=actor,
                project=task.project,
                task=task,
                kind=kind,
                title=title,
                body=body,
            )
            if item:
                created.append(item)
        return created

    @classmethod
    def assignment_changes(cls, task, actor, old_assignee_id=None, old_qa_assignee_id=None):
        if task.assignee_id and task.assignee_id != old_assignee_id:
            cls.create(
                recipient=task.assignee,
                actor=actor,
                project=task.project,
                task=task,
                kind=Notification.Kind.TASK_ASSIGNED,
                title=f"You were assigned: {task.title}",
                body=f"{task.project.key} / {task.get_status_display()}",
            )
        if task.qa_assignee_id and task.qa_assignee_id != old_qa_assignee_id:
            cls.create(
                recipient=task.qa_assignee,
                actor=actor,
                project=task.project,
                task=task,
                kind=Notification.Kind.QA_ASSIGNED,
                title=f"You were assigned as QA: {task.title}",
                body=f"{task.project.key} / {task.get_status_display()}",
            )

    @classmethod
    def status_change(cls, task, actor, old_status, new_status, plan=None):
        if old_status == new_status:
            return []
        plan_name = plan.name if plan else (task.plan.name if task.plan else "Task Log")
        return cls.for_task(
            task=task,
            actor=actor,
            kind=Notification.Kind.STATUS_CHANGED,
            title=f"Status changed: {task.title}",
            body=f"{old_status} to {new_status} in {plan_name}",
        )

    @classmethod
    def comment(cls, task, actor, comment):
        return cls.for_task(
            task=task,
            actor=actor,
            kind=Notification.Kind.COMMENT,
            title=f"New comment on {task.title}",
            body=comment.body,
            include_creator=True,
        )
