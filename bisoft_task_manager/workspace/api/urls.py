from django.urls import path

from . import auth, dashboard, notifications, projects, tasks


urlpatterns = [
    path("auth/login/", auth.login, name="api_login"),
    path("dashboard/", dashboard.dashboard, name="api_dashboard"),
    path("notifications/", notifications.notification_list, name="api_notification_list"),
    path("notifications/<int:notification_id>/read/", notifications.notification_read, name="api_notification_read"),
    path("projects/", projects.project_list, name="api_project_list"),
    path("projects/<int:project_id>/", projects.project_detail, name="api_project_detail"),
    path("projects/<int:project_id>/activity/", projects.project_activity, name="api_project_activity"),
    path("projects/<int:project_id>/plans/<int:plan_id>/board/", projects.plan_board, name="api_plan_board"),
    path("projects/<int:project_id>/tasks/", tasks.task_list, name="api_task_list"),
    path("projects/<int:project_id>/tasks/create/", tasks.task_create, name="api_task_create"),
    path("projects/<int:project_id>/tasks/move/", projects.move_task, name="api_task_move"),
    path("projects/<int:project_id>/tasks/<int:task_id>/", tasks.task_detail, name="api_task_detail"),
    path("projects/<int:project_id>/tasks/<int:task_id>/update/", tasks.task_update, name="api_task_update"),
    path("projects/<int:project_id>/tasks/<int:task_id>/comments/", tasks.task_comment, name="api_task_comment"),
]
