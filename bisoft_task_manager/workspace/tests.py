import json
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from .forms import NewProjectUserForm, OrganizationRegistrationForm
from .models import ActivityLog, BoardStatus, Comment, Notification, Organization, Plan, PlanMemberReport, Project, ProjectMembership, Task, UserProfile


class WorkspacePermissionTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser("super", "super@example.com", "pass12345")
        self.viewer = User.objects.create_user("viewer", password="pass12345")
        self.editor = User.objects.create_user("editor", password="pass12345")
        self.admin = User.objects.create_user("admin", password="pass12345")
        self.project = Project.objects.create(name="BiSoft", key="BS", owner=self.superuser)
        ProjectMembership.objects.create(project=self.project, user=self.viewer, role=ProjectMembership.Role.VIEWER)
        ProjectMembership.objects.create(project=self.project, user=self.editor, role=ProjectMembership.Role.EDITOR)
        ProjectMembership.objects.create(project=self.project, user=self.admin, role=ProjectMembership.Role.ADMIN)
        self.plan = Plan.objects.create(project=self.project, name="Plan 1", sequence=1)
        self.task = Task.objects.create(project=self.project, plan=self.plan, title="Test task", status=Task.Status.TODO, created_by=self.admin)

    def test_viewer_can_comment(self):
        self.client.login(username="viewer", password="pass12345")
        response = self.client.post(reverse("task_detail", args=[self.project.id, self.task.id]), {"body": "Looks good"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Comment.objects.filter(task=self.task, author=self.viewer).exists())

    def test_viewer_cannot_move_task(self):
        self.client.login(username="viewer", password="pass12345")
        response = self.client.post(
            reverse("task_move_api", args=[self.project.id]),
            data=json.dumps({"task_id": self.task.id, "plan_id": self.plan.id, "status": Task.Status.DONE}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_assignee_can_update_only_own_time_and_status(self):
        self.task.assignee = self.viewer
        self.task.qa_assignee = self.editor
        self.task.qa_actual_minutes = 20
        self.task.save()
        self.client.login(username="viewer", password="pass12345")
        response = self.client.post(reverse("task_edit", args=[self.project.id, self.task.id]), {
            "title": "Changed by viewer",
            "description": "Tampered",
            "task_type": Task.TaskType.ADDITIONAL,
            "priority": Task.Priority.URGENT,
            "plan": self.plan.id,
            "status": Task.Status.IN_PROGRESS,
            "parent": "",
            "assignee": self.editor.id,
            "qa_assignee": self.viewer.id,
            "estimated_minutes": 999,
            "assignee_actual_minutes": 35,
            "qa_actual_minutes": 999,
            "due_date": "",
        })
        self.assertEqual(response.status_code, 302)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Test task")
        self.assertEqual(self.task.status, Task.Status.IN_PROGRESS)
        self.assertEqual(self.task.assignee_actual_minutes, 35)
        self.assertEqual(self.task.qa_actual_minutes, 20)
        self.assertEqual(self.task.actual_minutes, 55)

    def test_assigned_viewer_can_move_own_task_status(self):
        self.task.assignee = self.viewer
        self.task.save()
        self.client.login(username="viewer", password="pass12345")
        response = self.client.post(
            reverse("task_move_api", args=[self.project.id]),
            data=json.dumps({"task_id": self.task.id, "plan_id": self.plan.id, "status": Task.Status.REVIEW, "order": 0}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.Status.REVIEW)

    def test_editor_can_move_task(self):
        self.client.login(username="editor", password="pass12345")
        response = self.client.post(
            reverse("task_move_api", args=[self.project.id]),
            data=json.dumps({"task_id": self.task.id, "plan_id": self.plan.id, "status": Task.Status.DONE, "order": 0}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, Task.Status.DONE)

    def test_jwt_login_and_dashboard_api(self):
        response = self.client.post(
            reverse("api_login"),
            data=json.dumps({"username": "viewer", "password": "pass12345"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        token = response.json()["data"]["access"]
        response = self.client.get(reverse("api_dashboard"), HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["user"]["username"], "viewer")

    def test_jwt_protected_api_requires_token(self):
        response = self.client.get(reverse("api_dashboard"))
        self.assertEqual(response.status_code, 401)

    def test_admin_can_add_dynamic_status_and_editor_can_move_to_it(self):
        self.client.login(username="admin", password="pass12345")
        response = self.client.post(reverse("project_statuses", args=[self.project.id]), {
            "action": "create",
            "create-label": "Blocked",
            "create-key": "",
            "create-order": 25,
            "create-is_done": "",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(BoardStatus.objects.filter(project=self.project, key="BLOCKED", label="Blocked").exists())

        self.client.login(username="editor", password="pass12345")
        response = self.client.post(
            reverse("task_move_api", args=[self.project.id]),
            data=json.dumps({"task_id": self.task.id, "plan_id": self.plan.id, "status": "BLOCKED", "order": 0}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "BLOCKED")
        self.assertEqual(self.task.get_status_display(), "Blocked")

    def test_task_can_have_qa_assignee_from_project_members(self):
        self.client.login(username="admin", password="pass12345")
        response = self.client.post(reverse("task_create", args=[self.project.id]), {
            "title": "Task with QA",
            "description": "Needs QA review",
            "task_type": Task.TaskType.STANDARD,
            "priority": Task.Priority.MEDIUM,
            "plan": self.plan.id,
            "status": Task.Status.TODO,
            "parent": "",
            "assignee": self.editor.id,
            "qa_assignee": self.viewer.id,
            "estimated_minutes": 60,
            "assignee_actual_minutes": 45,
            "qa_actual_minutes": 15,
            "due_date": "",
        })
        self.assertEqual(response.status_code, 302)
        task = Task.objects.get(title="Task with QA")
        self.assertEqual(task.qa_assignee, self.viewer)
        self.assertEqual(task.actual_minutes, 60)
        self.assertTrue(Notification.objects.filter(recipient=self.editor, task=task, kind=Notification.Kind.TASK_ASSIGNED).exists())
        self.assertTrue(Notification.objects.filter(recipient=self.viewer, task=task, kind=Notification.Kind.QA_ASSIGNED).exists())

    def test_comment_notifies_assigned_task_users(self):
        self.task.assignee = self.editor
        self.task.qa_assignee = self.viewer
        self.task.save()
        self.client.login(username="admin", password="pass12345")
        response = self.client.post(reverse("task_detail", args=[self.project.id, self.task.id]), {"body": "Please check this"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Notification.objects.filter(recipient=self.editor, task=self.task, kind=Notification.Kind.COMMENT).exists())
        self.assertTrue(Notification.objects.filter(recipient=self.viewer, task=self.task, kind=Notification.Kind.COMMENT).exists())

    def test_status_move_notifies_assigned_task_users(self):
        self.task.assignee = self.viewer
        self.task.qa_assignee = self.editor
        self.task.save()
        self.client.login(username="admin", password="pass12345")
        response = self.client.post(
            reverse("task_move_api", args=[self.project.id]),
            data=json.dumps({"task_id": self.task.id, "plan_id": self.plan.id, "status": Task.Status.REVIEW, "order": 0}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Notification.objects.filter(recipient=self.viewer, task=self.task, kind=Notification.Kind.STATUS_CHANGED).exists())
        self.assertTrue(Notification.objects.filter(recipient=self.editor, task=self.task, kind=Notification.Kind.STATUS_CHANGED).exists())

    def test_user_can_mark_notification_read(self):
        notification = Notification.objects.create(
            recipient=self.viewer,
            actor=self.admin,
            project=self.project,
            task=self.task,
            kind=Notification.Kind.TASK_ASSIGNED,
            title="Assigned",
        )
        self.client.login(username="viewer", password="pass12345")
        response = self.client.get(reverse("notifications"))
        self.assertContains(response, "Assigned")
        response = self.client.post(reverse("notification_read", args=[notification.id]))
        self.assertEqual(response.status_code, 302)
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)

    def test_sidebar_shows_notification_bell_dropdown(self):
        Notification.objects.create(
            recipient=self.viewer,
            actor=self.admin,
            project=self.project,
            task=self.task,
            kind=Notification.Kind.TASK_ASSIGNED,
            title="Assigned",
        )
        self.client.login(username="viewer", password="pass12345")
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, 'id="nav-notification-bell"')
        self.assertContains(response, "notification-popover")
        self.assertContains(response, "Assigned")

    def test_plan_member_can_submit_report_comment_and_leave_days(self):
        self.client.login(username="viewer", password="pass12345")
        response = self.client.post(reverse("plan_report", args=[self.project.id, self.plan.id]), {
            "comment": "Plan worked well",
            "recommendation": "Add QA earlier",
            "conclusion": "Ready for next plan",
            "leave_days": "1.5",
        })
        self.assertEqual(response.status_code, 302)
        report = PlanMemberReport.objects.get(plan=self.plan, user=self.viewer)
        self.assertEqual(report.comment, "Plan worked well")
        self.assertEqual(str(report.leave_days), "1.5")

    def test_admin_can_complete_plan(self):
        self.client.login(username="admin", password="pass12345")
        response = self.client.post(reverse("plan_complete", args=[self.project.id, self.plan.id]))
        self.assertEqual(response.status_code, 302)
        self.plan.refresh_from_db()
        self.assertTrue(self.plan.is_closed)

    def test_comments_show_in_task_history_with_timestamp(self):
        self.client.login(username="viewer", password="pass12345")
        self.client.post(reverse("task_detail", args=[self.project.id, self.task.id]), {"body": "QA comment"})
        response = self.client.get(reverse("task_detail", args=[self.project.id, self.task.id]))
        self.assertContains(response, "QA comment")
        self.assertContains(response, "created this task")
        self.assertContains(response, "commented")

    def test_editor_cannot_open_members_page(self):
        self.client.login(username="editor", password="pass12345")
        response = self.client.get(reverse("project_members", args=[self.project.id]))
        self.assertEqual(response.status_code, 403)

    def test_project_user_list_does_not_show_password_reset(self):
        self.client.login(username="admin", password="pass12345")
        response = self.client.get(reverse("project_members", args=[self.project.id]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Reset Password")

    def test_dashboard_admin_user_list_has_password_reset(self):
        self.client.login(username="admin", password="pass12345")
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Users")
        self.assertContains(response, 'id="nav-users"')
        self.assertContains(response, reverse("user_password_reset", args=[self.viewer.id]))
        self.assertNotContains(response, "super@example.com")

    def test_dashboard_user_preview_shows_five_and_links_full_list(self):
        for index in range(6):
            user = User.objects.create_user(f"member{index}", password="pass12345")
            ProjectMembership.objects.create(project=self.project, user=user, role=ProjectMembership.Role.VIEWER)

        self.client.login(username="admin", password="pass12345")
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("users_list"))
        self.assertContains(response, 'id="btn-show-all-users"')
        self.assertContains(response, "<tbody>", html=False)

        response = self.client.get(reverse("users_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "member5")

    def test_dashboard_project_preview_shows_two_and_links_full_list(self):
        second = Project.objects.create(name="Second", key="S2", owner=self.superuser)
        third = Project.objects.create(name="Third", key="S3", owner=self.superuser)
        ProjectMembership.objects.create(project=second, user=self.admin, role=ProjectMembership.Role.ADMIN)
        ProjectMembership.objects.create(project=third, user=self.admin, role=ProjectMembership.Role.ADMIN)

        self.client.login(username="admin", password="pass12345")
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="btn-show-all-projects"')
        self.assertContains(response, reverse("projects_list"))

        response = self.client.get(reverse("projects_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Second")
        self.assertContains(response, "Third")

    def test_project_recent_activity_only_shows_current_user_task_history(self):
        assigned_task = Task.objects.create(project=self.project, plan=self.plan, title="Viewer assigned task", assignee=self.viewer, created_by=self.admin)
        other_task = Task.objects.create(project=self.project, plan=self.plan, title="Editor task", assignee=self.editor, created_by=self.admin)
        ActivityLog.objects.create(project=self.project, task=assigned_task, actor=self.editor, action="Updated task", detail="visible")
        ActivityLog.objects.create(project=self.project, task=other_task, actor=self.editor, action="Updated task", detail="hidden")
        ActivityLog.objects.create(project=self.project, task=assigned_task, actor=self.superuser, action="Updated task", detail="superadmin hidden")

        self.client.login(username="viewer", password="pass12345")
        response = self.client.get(reverse("project_detail", args=[self.project.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Viewer assigned task")
        self.assertNotContains(response, "Editor task")
        self.assertNotContains(response, "superadmin hidden")

    def test_latest_plan_displays_first(self):
        Plan.objects.create(project=self.project, name="Plan 2", sequence=2)
        self.client.login(username="viewer", password="pass12345")
        response = self.client.get(reverse("project_detail", args=[self.project.id]))
        content = response.content.decode()
        self.assertLess(content.index("Plan 2"), content.index("Plan 1"))

    def test_board_task_cards_include_popup_and_history_button(self):
        self.client.login(username="viewer", password="pass12345")
        response = self.client.get(reverse("board", args=[self.project.id, self.plan.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="task-modal"')
        self.assertContains(response, "task-modal-full-detail")
        self.assertContains(response, "task-full-detail-data")
        self.assertContains(response, "breadcrumb-bar")

    def test_board_page_does_not_show_complete_plan_button(self):
        self.client.login(username="admin", password="pass12345")
        response = self.client.get(reverse("board", args=[self.project.id, self.plan.id]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Complete Plan")
        self.assertNotContains(response, 'id="btn-complete-plan"')
        self.assertContains(response, 'id="btn-transfer-plan"')

    def test_plan_transfer_copies_selected_status_tasks_and_skips_done(self):
        destination = Plan.objects.create(project=self.project, name="Plan 2", sequence=2)
        self.task.status = Task.Status.IN_PROGRESS
        self.task.description = "Copy this"
        self.task.assignee = self.viewer
        self.task.qa_assignee = self.editor
        self.task.estimated_minutes = 90
        self.task.save()
        subtask = Task.objects.create(project=self.project, plan=self.plan, parent=self.task, title="Sub copy", status=Task.Status.IN_PROGRESS, created_by=self.admin)
        Comment.objects.create(task=self.task, author=self.viewer, body="Carry comment")
        done_task = Task.objects.create(project=self.project, plan=self.plan, title="Done task", status=Task.Status.DONE, created_by=self.admin)

        self.client.login(username="admin", password="pass12345")
        response = self.client.post(reverse("plan_transfer", args=[self.project.id, self.plan.id]), {
            "destination_plan": destination.id,
            "statuses": [Task.Status.IN_PROGRESS],
        })
        self.assertEqual(response.status_code, 302)
        copied = Task.objects.get(plan=destination, title="Test task")
        self.assertEqual(copied.status, Task.Status.IN_PROGRESS)
        self.assertEqual(copied.description, "Copy this")
        self.assertEqual(copied.assignee, self.viewer)
        self.assertEqual(copied.qa_assignee, self.editor)
        self.assertEqual(copied.estimated_minutes, 90)
        self.assertTrue(copied.comments.filter(body="Carry comment").exists())
        self.assertTrue(copied.subtasks.filter(title=subtask.title, status=Task.Status.IN_PROGRESS).exists())
        self.assertFalse(Task.objects.filter(plan=destination, title=done_task.title).exists())

    def test_board_editor_sees_column_add_task_links(self):
        self.client.login(username="editor", password="pass12345")
        response = self.client.get(reverse("board", args=[self.project.id, self.plan.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "task_type=STANDARD")
        self.assertContains(response, "task_type=ADDITIONAL")
        self.assertContains(response, "status=TODO")
        self.assertContains(response, 'title="Add task"', count=2)

    def test_task_create_prefills_status_and_type_from_board_plus(self):
        self.client.login(username="editor", password="pass12345")
        response = self.client.get(reverse("task_create", args=[self.project.id]), {
            "plan": self.plan.id,
            "task_type": Task.TaskType.ADDITIONAL,
            "status": Task.Status.REVIEW,
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'value="{Task.TaskType.ADDITIONAL}" selected')
        self.assertContains(response, f'value="{Task.Status.REVIEW}" selected')

    def test_task_detail_editor_sees_subtask_plus(self):
        self.client.login(username="editor", password="pass12345")
        response = self.client.get(reverse("task_detail", args=[self.project.id, self.task.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "+ Subtask")
        self.assertContains(response, "breadcrumb-bar")

    def test_same_user_can_be_added_to_different_project(self):
        second_project = Project.objects.create(name="Second Project", key="SP", owner=self.superuser)
        ProjectMembership.objects.create(project=second_project, user=self.superuser, role=ProjectMembership.Role.ADMIN)
        self.client.login(username="super", password="pass12345")
        response = self.client.post(reverse("project_members", args=[second_project.id]), {
            "action": "existing",
            "existing-user": self.viewer.id,
            "existing-role": ProjectMembership.Role.EDITOR,
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(ProjectMembership.objects.filter(project=second_project, user=self.viewer, role=ProjectMembership.Role.EDITOR).exists())
        self.assertTrue(ProjectMembership.objects.filter(project=self.project, user=self.viewer, role=ProjectMembership.Role.VIEWER).exists())

    def test_new_member_validation_stays_on_respective_fields(self):
        form = NewProjectUserForm(data={
            "username": "newmember",
            "first_name": "",
            "last_name": "User",
            "email": "",
            "role": ProjectMembership.Role.VIEWER,
            "password1": "ChangeMe123!",
            "password2": "Different123!",
        })
        self.assertFalse(form.is_valid())
        self.assertIn("first_name", form.errors)
        self.assertIn("password2", form.errors)
        self.assertNotIn("username", form.errors)

    def test_profile_picture_cannot_be_more_than_five_mb(self):
        large_picture = SimpleUploadedFile(
            "large-profile.png",
            b"0" * (5 * 1024 * 1024 + 1),
            content_type="image/png",
        )
        form = NewProjectUserForm(
            data={
                "username": "pictureuser",
                "first_name": "Picture",
                "last_name": "User",
                "email": "",
                "role": ProjectMembership.Role.VIEWER,
                "password1": "ChangeMe123!",
                "password2": "ChangeMe123!",
            },
            files={"profile_picture": large_picture},
        )
        self.assertFalse(form.is_valid())
        self.assertIn("profile_picture", form.errors)

    def test_profile_edit_does_not_allow_username_change(self):
        self.client.login(username="viewer", password="pass12345")
        response = self.client.post(reverse("profile_edit"), {
            "username": "changed",
            "first_name": "View",
            "last_name": "User",
            "email": "viewer@example.com",
        })
        self.assertEqual(response.status_code, 302)
        self.viewer.refresh_from_db()
        self.assertEqual(self.viewer.username, "viewer")
        self.assertEqual(self.viewer.first_name, "View")

    def test_admin_password_reset_forces_change_on_next_login(self):
        self.client.login(username="admin", password="pass12345")
        response = self.client.post(reverse("user_password_reset", args=[self.viewer.id]), {
            "new_password1": "TempChange123!",
            "new_password2": "TempChange123!",
        })
        self.assertEqual(response.status_code, 302)
        profile = UserProfile.objects.get(user=self.viewer)
        self.assertTrue(profile.must_change_password)

        self.client.logout()
        self.assertTrue(self.client.login(username="viewer", password="TempChange123!"))
        response = self.client.get(reverse("dashboard"))
        self.assertRedirects(response, reverse("force_password_change"))

        response = self.client.post(reverse("force_password_change"), {
            "old_password": "TempChange123!",
            "new_password1": "ChangedAgain123!",
            "new_password2": "ChangedAgain123!",
        })
        self.assertEqual(response.status_code, 302)
        profile.refresh_from_db()
        self.assertFalse(profile.must_change_password)

    def test_organization_registration_creates_owner_superadmin(self):
        response = self.client.post(reverse("organization_register"), {
            "organization_name": "New Office",
            "username": "orgowner",
            "password": "OrgPass123!",
        })
        self.assertEqual(response.status_code, 302)
        organization = Organization.objects.get(name="New Office")
        owner = User.objects.get(username="orgowner")
        self.assertEqual(organization.owner, owner)
        self.assertEqual(owner.profile.organization, organization)
        self.assertFalse(owner.is_superuser)

    def test_organization_registration_locks_for_one_hour(self):
        form = OrganizationRegistrationForm(data={
            "organization_name": "First Office",
            "username": "firstowner",
            "password": "OrgPass123!",
        })
        self.assertTrue(form.is_valid())
        form.save()

        blocked = OrganizationRegistrationForm(data={
            "organization_name": "Second Office",
            "username": "secondowner",
            "password": "OrgPass123!",
        })
        self.assertFalse(blocked.is_valid())
        self.assertIn("locked", str(blocked.errors).lower())

    def test_organization_owner_can_create_project_inside_organization(self):
        owner = User.objects.create_user("orgadmin", password="pass12345")
        organization = Organization.objects.create(name="Org Admin Office", owner=owner)
        UserProfile.objects.create(user=owner, organization=organization)

        self.client.login(username="orgadmin", password="pass12345")
        response = self.client.post(reverse("project_create"), {
            "name": "Org Project",
            "key": "ORG",
            "description": "Organization scoped project",
            "parent": "",
            "owner": owner.id,
            "is_active": "on",
        })
        self.assertEqual(response.status_code, 302)
        project = Project.objects.get(key="ORG")
        self.assertEqual(project.organization, organization)
        self.assertTrue(ProjectMembership.objects.filter(project=project, user=owner, role=ProjectMembership.Role.ADMIN).exists())

    def test_organization_owner_cannot_open_other_organization_project(self):
        owner_one = User.objects.create_user("ownerone", password="pass12345")
        owner_two = User.objects.create_user("ownertwo", password="pass12345")
        org_one = Organization.objects.create(name="One Org", owner=owner_one)
        org_two = Organization.objects.create(name="Two Org", owner=owner_two)
        UserProfile.objects.create(user=owner_one, organization=org_one)
        UserProfile.objects.create(user=owner_two, organization=org_two)
        foreign_project = Project.objects.create(name="Foreign", key="FOR", organization=org_two, owner=owner_two)

        self.client.login(username="ownerone", password="pass12345")
        response = self.client.get(reverse("project_detail", args=[foreign_project.id]))
        self.assertEqual(response.status_code, 403)
