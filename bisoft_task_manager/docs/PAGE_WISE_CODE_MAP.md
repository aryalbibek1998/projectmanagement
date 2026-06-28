# BiSoft Task Manager Page-Wise Code Map

## Frontend Templates

- Dashboard: `templates/workspace/dashboard.html`
- Project detail: `templates/workspace/project_detail.html`
- Board: `templates/workspace/board.html`
- Task log: `templates/workspace/task_log.html`
- Task create/edit: `templates/workspace/task_form.html`
- Task detail: `templates/workspace/task_detail.html`
- Project users: `templates/workspace/members.html`
- Board statuses: `templates/workspace/board_statuses.html`
- Plan report: `templates/workspace/plan_report.html`
- Profile: `templates/workspace/profile_form.html`
- Password pages: `templates/workspace/password_form.html`
- Login: `templates/registration/login.html`

## Frontend Assets

- Main UI styles: `static/css/app.css`
- Global UI behavior: `static/js/app.js`
- Board drag/drop and task popup: `static/js/board.js`
- Member form validation: `static/js/member-form.js`

## Backend Web Pages

- Page views: `workspace/views.py`
- URL routes: `workspace/urls.py`
- Forms: `workspace/forms.py`
- Models: `workspace/models.py`
- Permissions: `workspace/permissions.py`
- Rich text sanitizing/rendering: `workspace/rich_text.py`

## Backend JWT API

- API routes: `workspace/api/urls.py`
- JWT login: `workspace/api/auth.py`
- Dashboard API: `workspace/api/dashboard.py`
- Project, plan, board API: `workspace/api/projects.py`
- Task and comment API: `workspace/api/tasks.py`
- JSON serializers: `workspace/api/serializers.py`
- JWT and API helpers: `workspace/api/jwt.py`, `workspace/api/utils.py`

## Postman

- Collection: `postman/BiSoft_Task_Manager_API.postman_collection.json`
- Import this file in Postman.
- Run `Auth / Login - JWT` first.
- The collection automatically saves `access_token`.
