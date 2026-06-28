from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from workspace.models import Organization, Plan, Project, ProjectMembership, Task, UserProfile


class Command(BaseCommand):
    help = "Create a demo BiSoft project with users, plans and tasks."

    def handle(self, *args, **options):
        superuser, created = User.objects.get_or_create(username="superadmin", defaults={"email": "admin@bisoft.local", "is_staff": True, "is_superuser": True})
        if created:
            superuser.set_password("ChangeMe123!")
            superuser.save()

        editor, created = User.objects.get_or_create(username="editor", defaults={"email": "editor@bisoft.local"})
        if created:
            editor.set_password("ChangeMe123!")
            editor.save()

        viewer, created = User.objects.get_or_create(username="viewer", defaults={"email": "viewer@bisoft.local"})
        if created:
            viewer.set_password("ChangeMe123!")
            viewer.save()

        organization, _ = Organization.objects.get_or_create(name="BiSoft Demo", defaults={"owner": superuser})
        for user in [superuser, editor, viewer]:
            UserProfile.objects.update_or_create(user=user, defaults={"organization": organization})

        project, _ = Project.objects.get_or_create(
            organization=organization,
            key="BISOFT",
            defaults={"name": "BiSoft Office Tasks", "description": "Demo office task management project", "owner": superuser},
        )
        ProjectMembership.objects.update_or_create(project=project, user=superuser, defaults={"role": ProjectMembership.Role.ADMIN})
        ProjectMembership.objects.update_or_create(project=project, user=editor, defaults={"role": ProjectMembership.Role.EDITOR})
        ProjectMembership.objects.update_or_create(project=project, user=viewer, defaults={"role": ProjectMembership.Role.VIEWER})
        plan1, _ = Plan.objects.get_or_create(project=project, name="Plan 1", defaults={"sequence": 1, "goal": "Initial delivery plan"})
        Plan.objects.get_or_create(project=project, name="Plan 2", defaults={"sequence": 2, "goal": "Next delivery plan"})
        if not project.tasks.exists():
            Task.objects.create(project=project, title="Prepare requirements", description="Confirm workflow and access roles.", task_type=Task.TaskType.STANDARD, status=Task.Status.LOG, created_by=superuser, estimated_minutes=180)
            Task.objects.create(project=project, plan=plan1, title="Design Kanban board", task_type=Task.TaskType.STANDARD, status=Task.Status.IN_PROGRESS, created_by=superuser, assignee=editor, estimated_minutes=300, actual_minutes=90)
            Task.objects.create(project=project, plan=plan1, title="Urgent production support", task_type=Task.TaskType.ADDITIONAL, status=Task.Status.TODO, priority=Task.Priority.HIGH, created_by=superuser, assignee=editor, estimated_minutes=60)
        self.stdout.write(self.style.SUCCESS("Demo created. Login: superadmin / ChangeMe123!"))
