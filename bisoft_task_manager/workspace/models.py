from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils.text import slugify


MAX_PROFILE_PICTURE_SIZE = 5 * 1024 * 1024


def validate_profile_picture_size(file):
    if file and file.size > MAX_PROFILE_PICTURE_SIZE:
        raise ValidationError("Profile picture cannot be more than 5 MB.")


class Organization(models.Model):
    name = models.CharField(max_length=150, unique=True)
    slug = models.SlugField(max_length=170, unique=True, blank=True)
    owner = models.ForeignKey(User, on_delete=models.PROTECT, related_name="owned_organizations")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or "organization"
            slug = base_slug
            counter = 2
            while Organization.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Project(models.Model):
    organization = models.ForeignKey(Organization, null=True, blank=True, on_delete=models.CASCADE, related_name="projects")
    name = models.CharField(max_length=150)
    key = models.CharField(max_length=12, help_text="Short code inside this organization, e.g. BISOFT")
    description = models.TextField(blank=True)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="subprojects")
    owner = models.ForeignKey(User, on_delete=models.PROTECT, related_name="owned_projects")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["organization", "key"], name="unique_project_key_per_organization")]

    def __str__(self):
        return f"{self.key} - {self.name}"

    def get_absolute_url(self):
        return reverse("project_detail", args=[self.pk])


class ProjectMembership(models.Model):
    class Role(models.TextChoices):
        VIEWER = "VIEWER", "Viewer / Commenter"
        EDITOR = "EDITOR", "Editor / Task Mover"
        ADMIN = "ADMIN", "Project Admin"

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="project_memberships")
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.VIEWER)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["project", "user"], name="unique_project_member")]
        ordering = ["user__username"]

    def __str__(self):
        return f"{self.user.username} - {self.project.key} ({self.get_role_display()})"


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    organization = models.ForeignKey(Organization, null=True, blank=True, on_delete=models.SET_NULL, related_name="profiles")
    profile_picture = models.FileField(upload_to="profile_pictures/", blank=True, validators=[validate_profile_picture_size])
    must_change_password = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.username} profile"


class Plan(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="plans")
    name = models.CharField(max_length=100)
    sequence = models.PositiveSmallIntegerField(default=1)
    goal = models.TextField(blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    is_closed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sequence", "created_at"]
        constraints = [models.UniqueConstraint(fields=["project", "name"], name="unique_plan_name_per_project")]

    def __str__(self):
        return f"{self.project.key} / {self.name}"

    def get_absolute_url(self):
        return reverse("board", args=[self.project_id, self.pk])


class PlanMemberReport(models.Model):
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="member_reports")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="plan_reports")
    comment = models.TextField(blank=True)
    recommendation = models.TextField(blank=True)
    conclusion = models.TextField(blank=True)
    leave_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["plan", "user"], name="unique_plan_member_report")]
        ordering = ["user__username"]

    def __str__(self):
        return f"{self.plan} report by {self.user.username}"


class BoardStatus(models.Model):
    DEFAULT_STATUSES = [
        ("TODO", "To Do", 10, False),
        ("IN_PROGRESS", "In Progress", 20, False),
        ("REVIEW", "Review", 30, False),
        ("DONE", "Done", 40, True),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="board_statuses")
    key = models.CharField(max_length=40)
    label = models.CharField(max_length=80)
    order = models.PositiveSmallIntegerField(default=0)
    is_done = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "label"]
        constraints = [models.UniqueConstraint(fields=["project", "key"], name="unique_board_status_per_project")]

    def __str__(self):
        return f"{self.project.key} / {self.label}"

    @classmethod
    def ensure_defaults(cls, project):
        if not project or project.board_statuses.exists():
            return
        cls.objects.bulk_create([
            cls(project=project, key=key, label=label, order=order, is_done=is_done)
            for key, label, order, is_done in cls.DEFAULT_STATUSES
        ])

    @classmethod
    def default_key(cls, project):
        cls.ensure_defaults(project)
        return project.board_statuses.filter(is_active=True).order_by("order", "label").values_list("key", flat=True).first() or "TODO"


class Task(models.Model):
    class TaskType(models.TextChoices):
        STANDARD = "STANDARD", "Standard"
        ADDITIONAL = "ADDITIONAL", "Additional"

    class Status(models.TextChoices):
        LOG = "LOG", "Task Log"
        TODO = "TODO", "To Do"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        REVIEW = "REVIEW", "Review"
        DONE = "DONE", "Done"

    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"
        URGENT = "URGENT", "Urgent"

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="tasks")
    plan = models.ForeignKey(Plan, null=True, blank=True, on_delete=models.SET_NULL, related_name="tasks")
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="subtasks")
    title = models.CharField(max_length=220)
    description = models.TextField(blank=True)
    task_type = models.CharField(max_length=12, choices=TaskType.choices, default=TaskType.STANDARD)
    status = models.CharField(max_length=40, default=Status.LOG)
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.MEDIUM)
    assignee = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_tasks")
    qa_assignee = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="qa_tasks")
    estimated_minutes = models.PositiveSmallIntegerField(default=0)
    assignee_actual_minutes = models.PositiveSmallIntegerField(default=0)
    qa_actual_minutes = models.PositiveSmallIntegerField(default=0)
    actual_minutes = models.PositiveSmallIntegerField(default=0)
    due_date = models.DateField(null=True, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="created_tasks")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "-priority", "created_at"]

    def clean(self):
        if self.plan and self.plan.project_id != self.project_id:
            raise ValidationError("Selected plan must belong to the same project.")
        if self.parent and self.parent.project_id != self.project_id:
            raise ValidationError("Parent task must belong to the same project.")
        if self.parent_id and self.pk and self.parent_id == self.pk:
            raise ValidationError("A task cannot be its own parent.")
        if self.plan_id and self.status == self.Status.LOG:
            raise ValidationError("Planned tasks must use a board status.")
        if self.plan_id and self.project_id:
            BoardStatus.ensure_defaults(self.project)
            if not self.project.board_statuses.filter(key=self.status, is_active=True).exists():
                raise ValidationError("Selected status must be active on this project board.")

    def save(self, *args, **kwargs):
        if self.plan_id and self.status == self.Status.LOG:
            self.status = BoardStatus.default_key(self.project)
        if not self.plan_id:
            self.status = self.Status.LOG
        split_total = (self.assignee_actual_minutes or 0) + (self.qa_actual_minutes or 0)
        if split_total:
            self.actual_minutes = split_total
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.project.key}-{self.pk or 'NEW'} {self.title}"

    def get_absolute_url(self):
        return reverse("task_detail", args=[self.project_id, self.pk])

    def get_status_display(self):
        if self.status == self.Status.LOG:
            return "Task Log"
        try:
            return self.project.board_statuses.get(key=self.status).label
        except BoardStatus.DoesNotExist:
            return self.status.replace("_", " ").title()

    @property
    def estimate_hours(self):
        return round(self.estimated_minutes / 60, 2)

    @property
    def actual_hours(self):
        return round(self.actual_minutes / 60, 2)

    @property
    def assignee_actual_hours(self):
        return round(self.assignee_actual_minutes / 60, 2)

    @property
    def qa_actual_hours(self):
        return round(self.qa_actual_minutes / 60, 2)


class Comment(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="task_comments")
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Comment by {self.author.username} on task {self.task_id}"


class ActivityLog(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="activity_logs")
    task = models.ForeignKey(Task, null=True, blank=True, on_delete=models.CASCADE, related_name="activity_logs")
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="task_activities")
    action = models.CharField(max_length=100)
    detail = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} - {self.project.key}"


class Notification(models.Model):
    class Kind(models.TextChoices):
        TASK_ASSIGNED = "TASK_ASSIGNED", "Task assigned"
        QA_ASSIGNED = "QA_ASSIGNED", "QA assigned"
        COMMENT = "COMMENT", "Comment"
        STATUS_CHANGED = "STATUS_CHANGED", "Status changed"

    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    actor = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="sent_notifications")
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="notifications")
    task = models.ForeignKey(Task, null=True, blank=True, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    title = models.CharField(max_length=180)
    body = models.TextField(blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "-created_at"]),
            models.Index(fields=["task", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.recipient.username}: {self.title}"
