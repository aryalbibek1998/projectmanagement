from django.contrib import admin
from .models import ActivityLog, BoardStatus, Comment, Notification, Organization, Plan, PlanMemberReport, Project, ProjectMembership, Task, UserProfile


class MembershipInline(admin.TabularInline):
    model = ProjectMembership
    extra = 1


class BoardStatusInline(admin.TabularInline):
    model = BoardStatus
    extra = 0


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "created_at")
    search_fields = ("name", "owner__username")


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("key", "name", "organization", "parent", "owner", "is_active")
    search_fields = ("key", "name", "organization__name")
    list_filter = ("organization", "is_active")
    inlines = [MembershipInline, BoardStatusInline]


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("name", "project", "sequence", "is_closed")
    list_filter = ("project", "is_closed")


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "project", "plan", "task_type", "status", "priority", "assignee")
    list_filter = ("project", "plan", "task_type", "status", "priority")
    search_fields = ("title", "description")


admin.site.register(Comment)
admin.site.register(ActivityLog)
admin.site.register(Notification)
admin.site.register(BoardStatus)
admin.site.register(UserProfile)
admin.site.register(PlanMemberReport)
