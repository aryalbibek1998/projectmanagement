from datetime import timedelta

from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, SetPasswordForm, UserCreationForm
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from .models import BoardStatus, Comment, MAX_PROFILE_PICTURE_SIZE, Organization, Plan, PlanMemberReport, Project, ProjectMembership, Task, UserProfile
from .rich_text import sanitize_rich_text


class StyledFormMixin:
    def apply_styles(self):
        prefix = f"{self.prefix}_" if self.prefix else ""
        for name, field in self.fields.items():
            css = "form-control"
            if isinstance(field.widget, forms.CheckboxInput):
                css = "form-check-input"
            field.widget.attrs.setdefault("class", css)
            # Stable ids make browser automation and future UI tests easier.
            field.widget.attrs.setdefault("id", f"id_{prefix}{name}".replace("-", "_"))


class RememberMeAuthenticationForm(StyledFormMixin, AuthenticationForm):
    remember_me = forms.BooleanField(required=False, label="Remember me")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()


class OrganizationRegistrationForm(StyledFormMixin, forms.Form):
    organization_name = forms.CharField(max_length=150, label="Organization Name")
    username = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password"].widget.attrs["autocomplete"] = "new-password"
        self.apply_styles()

    def clean(self):
        data = super().clean()
        latest = Organization.objects.order_by("-created_at").first()
        if latest and latest.created_at > timezone.now() - timedelta(hours=1):
            unlock_at = timezone.localtime(latest.created_at + timedelta(hours=1))
            raise forms.ValidationError(f"New organization registration is locked until {unlock_at:%Y-%m-%d %H:%M}.")
        return data

    def clean_organization_name(self):
        name = self.cleaned_data["organization_name"].strip()
        if Organization.objects.filter(name__iexact=name).exists():
            raise forms.ValidationError("This organization is already registered.")
        return name

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("This username is already used.")
        return username

    @transaction.atomic
    def save(self):
        user = User.objects.create_user(
            username=self.cleaned_data["username"],
            password=self.cleaned_data["password"],
        )
        organization = Organization.objects.create(
            name=self.cleaned_data["organization_name"],
            owner=user,
        )
        UserProfile.objects.update_or_create(
            user=user,
            defaults={"organization": organization},
        )
        return organization, user


class ProjectForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Project
        fields = ["name", "key", "description", "parent", "owner", "is_active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.organization = getattr(getattr(user, "profile", None), "organization", None)
        if user and not user.is_superuser:
            self.fields["parent"].queryset = Project.objects.filter(organization=self.organization, is_active=True)
            self.fields["owner"].queryset = User.objects.filter(profile__organization=self.organization, is_active=True).order_by("username")
        elif self.instance and self.instance.organization_id:
            self.fields["parent"].queryset = Project.objects.filter(organization=self.instance.organization, is_active=True)
            self.fields["owner"].queryset = User.objects.filter(profile__organization=self.instance.organization, is_active=True).order_by("username")
        self.apply_styles()

    def clean_key(self):
        key = self.cleaned_data["key"].strip().upper()
        if self.organization and Project.objects.filter(organization=self.organization, key=key).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This project key already exists in your organization.")
        return key


class PlanForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Plan
        fields = ["name", "sequence", "goal", "start_date", "end_date", "is_closed"]
        widgets = {
            "goal": forms.Textarea(attrs={"rows": 3}),
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()


class TaskForm(StyledFormMixin, forms.ModelForm):
    status = forms.ChoiceField()

    class Meta:
        model = Task
        fields = [
            "title", "description", "task_type", "priority", "plan", "status", "parent",
            "assignee", "qa_assignee", "estimated_minutes", "assignee_actual_minutes",
            "qa_actual_minutes", "due_date",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5, "data-rich-text": "true"}),
            "due_date": forms.DateInput(attrs={"type": "date"}),
        }
        help_texts = {
            "estimated_minutes": "Example: 120 = 2 hours",
            "assignee_actual_minutes": "Actual time spent by assignee in minutes",
            "qa_actual_minutes": "Actual time spent by QA in minutes",
        }

    def __init__(self, *args, project=None, current_task=None, user=None, can_manage_task=False, **kwargs):
        super().__init__(*args, **kwargs)
        if project:
            BoardStatus.ensure_defaults(project)
            self.instance.project = project
            member_ids = project.memberships.values_list("user_id", flat=True)
            members = User.objects.filter(id__in=member_ids, is_active=True).order_by("username")
            self.fields["assignee"].queryset = members
            self.fields["qa_assignee"].queryset = members
            self.fields["plan"].queryset = project.plans.all()
            self.fields["status"].choices = [(Task.Status.LOG, "Task Log")] + [
                (status.key, status.label) for status in project.board_statuses.filter(is_active=True)
            ]
            parent_qs = project.tasks.filter(parent__isnull=True)
            if current_task and current_task.pk:
                parent_qs = parent_qs.exclude(pk=current_task.pk)
            self.fields["parent"].queryset = parent_qs
        if current_task and user and not can_manage_task:
            allowed_fields = {"status"}
            if current_task.assignee_id == user.id:
                allowed_fields.add("assignee_actual_minutes")
            if current_task.qa_assignee_id == user.id:
                allowed_fields.add("qa_actual_minutes")
            for name, field in self.fields.items():
                if name not in allowed_fields:
                    field.disabled = True
                    field.widget.attrs["readonly"] = "readonly"
            self.fields["status"].help_text = "Assigned members can update task status."
            if current_task.assignee_id == user.id:
                self.fields["assignee_actual_minutes"].help_text = "You are the assignee. Fill your actual time here."
            if current_task.qa_assignee_id == user.id:
                self.fields["qa_actual_minutes"].help_text = "You are the QA assignee. Fill your QA actual time here."
        self.apply_styles()

    def clean_description(self):
        return sanitize_rich_text(self.cleaned_data.get("description"))


class CommentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["body"]
        widgets = {"body": forms.Textarea(attrs={"rows": 3, "placeholder": "Write a comment...", "data-rich-text": "true"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()

    def clean_body(self):
        return sanitize_rich_text(self.cleaned_data.get("body"))


class PlanMemberReportForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = PlanMemberReport
        fields = ["comment", "recommendation", "conclusion", "leave_days"]
        widgets = {
            "comment": forms.Textarea(attrs={"rows": 3, "data-rich-text": "true"}),
            "recommendation": forms.Textarea(attrs={"rows": 3, "data-rich-text": "true"}),
            "conclusion": forms.Textarea(attrs={"rows": 3, "data-rich-text": "true"}),
        }
        help_texts = {"leave_days": "Number of leave days taken during this plan."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()

    def clean_comment(self):
        return sanitize_rich_text(self.cleaned_data.get("comment"))

    def clean_recommendation(self):
        return sanitize_rich_text(self.cleaned_data.get("recommendation"))

    def clean_conclusion(self):
        return sanitize_rich_text(self.cleaned_data.get("conclusion"))


class PlanTransferForm(StyledFormMixin, forms.Form):
    destination_plan = forms.ModelChoiceField(queryset=Plan.objects.none(), label="Transfer to plan")
    statuses = forms.MultipleChoiceField(
        choices=[],
        label="Statuses to transfer",
        widget=forms.CheckboxSelectMultiple,
        help_text="Done/completed statuses are excluded from transfer.",
    )

    def __init__(self, *args, project=None, current_plan=None, **kwargs):
        super().__init__(*args, **kwargs)
        if project:
            self.fields["destination_plan"].queryset = project.plans.filter(is_closed=False).exclude(pk=getattr(current_plan, "pk", None)).order_by("sequence", "created_at")
            self.fields["statuses"].choices = [
                (status.key, status.label)
                for status in project.board_statuses.filter(is_active=True, is_done=False).order_by("order", "label")
            ]
        self.apply_styles()


class BoardStatusForm(StyledFormMixin, forms.ModelForm):
    key = forms.CharField(required=False, help_text="Optional. Example: BLOCKED. Leave blank to create from the label.")

    class Meta:
        model = BoardStatus
        fields = ["label", "key", "order", "is_done"]
        help_texts = {
            "is_done": "Mark statuses like Done, Released, or Closed as completed work.",
        }

    def __init__(self, *args, project=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.project = project or getattr(self.instance, "project", None)
        if self.instance and self.instance.pk:
            self.fields["key"].disabled = True
        self.apply_styles()

    def clean_key(self):
        if self.instance and self.instance.pk:
            return self.instance.key
        label = self.cleaned_data.get("label", "")
        key = self.cleaned_data.get("key") or label
        key = slugify(key).replace("-", "_").upper()
        if not key:
            raise forms.ValidationError("Status key is required.")
        if self.project and BoardStatus.objects.filter(project=self.project, key=key).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This status key already exists for this project.")
        return key


class ExistingMemberForm(StyledFormMixin, forms.Form):
    user = forms.ModelChoiceField(queryset=User.objects.filter(is_active=True).order_by("username"))
    role = forms.ChoiceField(choices=ProjectMembership.Role.choices)

    def __init__(self, *args, project=None, **kwargs):
        super().__init__(*args, **kwargs)
        if project:
            current_ids = project.memberships.values_list("user_id", flat=True)
            self.fields["user"].queryset = User.objects.filter(
                is_active=True,
                profile__organization=project.organization,
            ).exclude(id__in=current_ids).order_by("username")
        self.apply_styles()


class NewProjectUserForm(StyledFormMixin, UserCreationForm):
    email = forms.EmailField(required=False)
    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=False)
    profile_picture = forms.FileField(required=False, help_text="Maximum file size: 5 MB.")
    role = forms.ChoiceField(choices=ProjectMembership.Role.choices)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["username", "first_name", "last_name", "email", "profile_picture", "role", "password1", "password2"]

    def __init__(self, *args, organization=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.organization = organization
        self.fields["username"].help_text = ""
        self.fields["password1"].help_text = ""
        self.fields["password2"].help_text = ""
        self.fields["profile_picture"].widget.attrs.update({
            "accept": "image/*",
            "data-max-file-size": str(MAX_PROFILE_PICTURE_SIZE),
        })
        self.apply_styles()

    def clean_profile_picture(self):
        profile_picture = self.cleaned_data.get("profile_picture")
        if profile_picture and profile_picture.size > MAX_PROFILE_PICTURE_SIZE:
            raise forms.ValidationError("Profile picture cannot be more than 5 MB.")
        return profile_picture

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.organization = self.organization
            profile.profile_picture = self.cleaned_data.get("profile_picture") or ""
            profile.save()
        return user


class UserProfileForm(StyledFormMixin, forms.ModelForm):
    profile_picture = forms.FileField(required=False, help_text="Maximum file size: 5 MB.")

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]

    def __init__(self, *args, profile=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.profile = profile
        self.fields["profile_picture"].widget.attrs.update({
            "accept": "image/*",
            "data-max-file-size": str(MAX_PROFILE_PICTURE_SIZE),
        })
        self.apply_styles()

    def clean_profile_picture(self):
        profile_picture = self.cleaned_data.get("profile_picture")
        if profile_picture and profile_picture.size > MAX_PROFILE_PICTURE_SIZE:
            raise forms.ValidationError("Profile picture cannot be more than 5 MB.")
        return profile_picture

    def save(self, commit=True):
        user = super().save(commit=commit)
        profile_picture = self.cleaned_data.get("profile_picture")
        if commit and profile_picture is not None:
            profile, _ = UserProfile.objects.get_or_create(user=user)
            if profile_picture:
                profile.profile_picture = profile_picture
                profile.save()
        return user


class StyledPasswordChangeForm(StyledFormMixin, PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()


class AdminPasswordResetForm(StyledFormMixin, SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_styles()


class TransferTaskForm(StyledFormMixin, forms.Form):
    destination_project = forms.ModelChoiceField(queryset=Project.objects.none())
    destination_plan = forms.ModelChoiceField(queryset=Plan.objects.none(), required=False)

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user and user.is_superuser:
            projects = Project.objects.filter(is_active=True)
        elif user:
            organization = getattr(getattr(user, "profile", None), "organization", None)
            if organization and organization.owner_id == user.id:
                projects = Project.objects.filter(organization=organization, is_active=True)
            else:
                projects = Project.objects.filter(
                    memberships__user=user,
                    memberships__role=ProjectMembership.Role.ADMIN,
                    is_active=True,
                ).distinct()
        else:
            projects = Project.objects.none()
        self.fields["destination_project"].queryset = projects
        self.fields["destination_plan"].queryset = Plan.objects.filter(project__in=projects, is_closed=False)
        self.apply_styles()

    def clean(self):
        data = super().clean()
        project = data.get("destination_project")
        plan = data.get("destination_plan")
        if plan and project and plan.project_id != project.id:
            raise forms.ValidationError("Destination plan must belong to the selected destination project.")
        return data
