# Project Structure and Page Map

## Backend files

- `bisoft_task_manager/settings.py` — application, database, static files, login and timezone settings.
- `bisoft_task_manager/urls.py` — root URLs for Django admin, login, logout and workspace routes.
- `workspace/models.py` — Project, ProjectMembership, Plan, Task, Comment and ActivityLog database models.
- `workspace/permissions.py` — Viewer, Editor, Project Admin and Main Admin permission rules.
- `workspace/forms.py` — project, plan, task, comment, user assignment and transfer forms.
- `workspace/views.py` — business logic for every screen and drag/drop API.
- `workspace/urls.py` — all application routes.
- `workspace/admin.py` — Django administration configuration.
- `workspace/tests.py` — automated permission and workflow tests.
- `workspace/management/commands/seed_demo.py` — optional demo data and sample users.

## Frontend pages

| Page | Template | Route | Purpose |
|---|---|---|---|
| Login | `templates/registration/login.html` | `/login/` | User and admin login |
| Dashboard | `templates/workspace/dashboard.html` | `/` | Assigned projects and active tasks |
| Create Project | `templates/workspace/form.html` | `/projects/new/` | Main Admin creates a project or subproject |
| Project Overview | `templates/workspace/project_detail.html` | `/projects/<id>/` | Plans, statistics and project activity |
| Task Log | `templates/workspace/task_log.html` | `/projects/<id>/task-log/` | Prepare tasks and pull them into a plan |
| Plan Kanban Board | `templates/workspace/board.html` | `/projects/<id>/plans/<id>/board/` | Drag/drop Standard and Additional tasks |
| Create/Edit Task | `templates/workspace/task_form.html` | `/projects/<id>/tasks/new/` | Task, time, assignee, type and parent task form |
| Task Details | `templates/workspace/task_detail.html` | `/projects/<id>/tasks/<id>/` | Comments, subtasks, history and time details |
| Transfer Task | `templates/workspace/form.html` | `/projects/<id>/tasks/<id>/transfer/` | Transfer between plans or projects |
| Project Users | `templates/workspace/members.html` | `/projects/<id>/members/` | Create user login and assign project role |

## Drag-and-drop workflow

`static/js/board.js` captures the dragged task card and sends a protected POST request to:

`/projects/<project_id>/api/tasks/move/`

The backend checks project permission, plan ownership and allowed status before changing the task.

## Branding and design

- `static/images/bisoft-logo.png` — optimized display version of the uploaded BiSoft logo.
- `static/images/bisoft-logo-original.png` — original uploaded BiSoft logo.
- `static/images/bisoft-mark.png` — compact browser/app icon.
- `static/css/app.css` — responsive red/pink BiSoft interface.
