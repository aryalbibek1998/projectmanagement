# BiSoft Office Task Manager

**BiSoft Office Task Manager** is a Django-based office task management system built for project teams that work in plans instead of sprints. It supports organization-level workspaces, project members, task logs, plan boards, drag-and-drop Kanban workflow, QA assignment, comments, notifications, reports, and JWT API access.

Copyright 2026 **BiSoft**. All rights reserved.

## 1. System Overview

BiSoft Office Task Manager helps an office team manage work from planning to delivery.

Main workflow:

1. Register an organization.
2. The organization username becomes the organization superadmin.
3. Create projects inside the organization.
4. Add users to projects with roles.
5. Prepare tasks in the Task Log.
6. Pull tasks into a plan.
7. Manage work on a drag-and-drop Kanban board.
8. Track assignee time, QA time, comments, history, and reports.
9. Transfer unfinished plan work to another plan when needed.

## 2. Technology

| Layer | Technology |
|---|---|
| Backend | Python, Django 5.2 LTS |
| Frontend | Django templates, HTML, CSS, vanilla JavaScript |
| Database | SQLite for local development |
| API Auth | JWT token system |
| API Testing | Postman collection |
| Branding | BiSoft logo, red/pink BiSoft UI standard |

## 3. Project Location

The project is located at:

```text
/Users/bibekaryal/Documents/BiProjectManagement/bisoft_task_manager
```

Important paths:

```text
bisoft_task_manager/
├── manage.py
├── README.md
├── requirements.txt
├── postman/
│   └── BiSoft_Task_Manager_API.postman_collection.json
├── docs/
│   └── PAGE_WISE_CODE_MAP.md
├── bisoft_task_manager/
│   ├── settings.py
│   └── urls.py
├── workspace/
│   ├── models.py
│   ├── services.py
│   ├── views.py
│   ├── forms.py
│   ├── permissions.py
│   ├── notifications.py
│   ├── rich_text.py
│   ├── api/
│   └── tests.py
├── templates/
│   ├── registration/
│   └── workspace/
└── static/
    ├── css/app.css
    ├── js/app.js
    ├── js/board.js
    └── images/
```

## 4. Local Setup

Run from the project folder:

```bash
cd /Users/bibekaryal/Documents/BiProjectManagement/bisoft_task_manager
```

Create and activate a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Apply database migrations:

```bash
python manage.py migrate
```

Create a Django global superuser if needed:

```bash
python manage.py createsuperuser
```

Run the project:

```bash
python manage.py runserver 127.0.0.1:8000
```

Open:

```text
http://127.0.0.1:8000/
```

## 5. Demo Data

To create sample BiSoft demo data:

```bash
python manage.py seed_demo
```

Demo users:

| Username | Password |
|---|---|
| superadmin | ChangeMe123! |
| editor | ChangeMe123! |
| viewer | ChangeMe123! |

Change demo passwords before using outside local testing.

## 6. Login And Organization Registration

### 6.1 Login

Open:

```text
http://127.0.0.1:8000/login/
```

Login fields:

- Username
- Password
- Remember me

The password field includes a show/hide icon.

### 6.2 Organization Registration

From the login page, click **Register Organization**.

Direct URL:

```text
http://127.0.0.1:8000/organizations/register/
```

Organization registration fields:

| Field | Purpose |
|---|---|
| Organization Name | Creates a new independent organization workspace |
| Username | Creates the organization superadmin user |
| Password | Password for the organization superadmin |

After registration:

- The new user is logged in automatically.
- That user becomes the superadmin for that organization.
- The organization can create its own projects and users.
- Data from one organization is separated from other organizations.

### 6.3 One-Hour Organization Lock

After one organization is registered, the system blocks another new organization registration for **1 hour**.

This protects the first setup flow and prevents repeated accidental organization creation.

## 7. User Types And Permissions

There are system-level and project-level permissions.

### 7.1 Main Admin

The Django global superuser is the **Main Admin**.

Main Admin can:

- Access all organizations.
- Access all projects.
- Use Django admin.
- Manage the complete system.

### 7.2 Organization Superadmin

The user created during organization registration is the **Organization Superadmin**.

Organization Superadmin can:

- Manage only their own organization.
- Create projects in their organization.
- View organization users.
- Reset passwords for users in their organization.
- Add users to organization projects.
- Manage all projects inside their own organization.

Organization Superadmin cannot manage another organization.

### 7.3 Project Roles

| Role | Permissions |
|---|---|
| Viewer / Commenter | View project, board, task details, comments, history, and add comments |
| Editor / Task Mover | Viewer permissions plus create, edit, move tasks, update estimates and actual time |
| Project Admin | Full control inside assigned project, including users, plans, board statuses, transfers and deletion |

## 8. Dashboard Manual

Open:

```text
http://127.0.0.1:8000/
```

Dashboard shows:

- Task status overview
- First 2 projects by default
- Show all projects button
- My active tasks
- First 5 users by default for admin users
- Show all users button
- Notification bell
- Sidebar project list

Use dashboard for quick office overview.

## 9. Project Manual

### 9.1 Create Project

Available to Main Admin and Organization Superadmin.

Click:

```text
+ New Project
```

Project fields:

| Field | Description |
|---|---|
| Name | Project name |
| Key | Short project code, unique inside the organization |
| Description | Project description |
| Parent | Optional parent project |
| Owner | Project owner |
| Active | Project active/inactive |

Project keys are organization-scoped, so two different organizations can use the same key independently.

### 9.2 Project Overview

Project overview shows:

- Total tasks
- Task Log count
- Done count
- Estimated hours
- Actual hours
- Plans
- Recent activity
- Project action buttons

Recent activity for normal users shows only activity related to their assigned or QA tasks. Superadmin details are not shown to normal users.

## 10. User Management Manual

### 10.1 Users Page

Open from sidebar:

```text
Users
```

Dashboard shows first 5 users. Click **Show all** to open full user list.

User list includes:

- User name
- Email
- Projects and roles
- Profile permission information
- Password reset button for allowed admins

### 10.2 Add Existing User To Project

Project Admin can add an existing organization user to a project.

One user can belong to multiple projects with different roles.

### 10.3 Create New Project User

Project Admin can create a new login and add it to the current project.

Fields:

- Username
- First name
- Last name
- Email
- Profile picture
- Role
- Password
- Password confirmation

Validation displays near the related field.

Profile picture limit:

```text
Maximum 5 MB
```

### 10.4 Password Reset

Admins can reset user passwords.

After admin reset:

- User must change password on next login.
- Username cannot be edited.
- User can change their own password from profile menu.

## 11. Profile Manual

Click the profile area in the sidebar.

Options:

- Profile Details
- Change Password
- Logout

Profile Details allows:

- First name
- Last name
- Email
- Profile picture

Username cannot be edited because username is used for login.

## 12. Plan Manual

### 12.1 Create Plan

Inside a project, click:

```text
New Plan
```

Plan fields:

- Name
- Sequence
- Goal
- Start date
- End date
- Closed status

Latest plans display at top of project overview.

### 12.2 Plan Board

Open a plan to view its Kanban board.

Board sections:

- Standard Tasks
- Additional Tasks

Each section has board columns based on project statuses.

Default statuses:

- To Do
- In Progress
- Review
- Done

Project Admin can add more statuses from **Board Statuses**.

### 12.3 Complete Plan

Complete Plan is available outside the board page where plan management is shown.

### 12.4 Transfer Plan

From a plan board, use:

```text
Transfer Plan
```

Transfer Plan copies unfinished tasks from the current plan into another selected plan.

Rules:

- Superadmin or Project Admin selects destination plan.
- Admin selects which statuses to transfer.
- Done/completed statuses are not copied.
- Task details are copied.
- Subtasks are copied.
- Comments are copied.
- Assignee and QA assignee are copied.
- Estimated time and actual time are copied.

Use this when unfinished work needs to continue in the next plan.

## 13. Task Log Manual

Task Log is the place for preparing future work before it is committed to a plan.

Use Task Log to:

- Create standard tasks.
- Create additional tasks.
- Keep tasks unplanned.
- Pull selected tasks into a plan.

Task Log tasks are not shown on a plan board until pulled into a plan.

## 14. Task Manual

### 14.1 Create Task

Task fields:

| Field | Purpose |
|---|---|
| Title | Task title |
| Description | Full rich-text task details |
| Task Type | Standard or Additional |
| Priority | Low, Medium, High, Urgent |
| Plan | Optional plan |
| Status | Task Log or board status |
| Parent | Optional parent task |
| Assignee | Main task assignee |
| QA Assignee | QA/QC assignee |
| Estimated minutes | Estimated work time |
| Assignee actual minutes | Time spent by assignee |
| QA actual minutes | Time spent by QA |
| Due date | Deadline |

If a task is assigned to a plan, it must use an active board status.

### 14.2 Subtasks

Every main task can have subtasks.

From task detail page, click:

```text
+ Subtask
```

Subtasks follow the parent project and can be tracked separately.

### 14.3 Task Details

Task detail page shows:

- Description
- Priority
- Subtasks
- Comments
- Task Details panel
- History panel
- Edit Task
- Transfer
- Delete Task for admins

### 14.4 Comments

All project members can comment according to role permissions.

Comments are added to task history with:

- Comment author
- Date and time
- Comment body

### 14.5 Task History

Task history includes:

- Task created by
- Task created date/time
- Comments
- Status changes
- Task moves
- Transfers
- Other activity log events

On the board, clicking a task opens a popup with task details and history.

## 15. Kanban Board Manual

Open:

```text
Project > Plan > Board
```

Board features:

- Drag-and-drop task cards.
- Dynamic board statuses.
- Standard task section.
- Additional task section.
- Assignee filter.
- Search by task text.
- Task popup on click.
- Add task using plus button at the first level.
- Assignee/QA display on task cards.

### 15.1 Move Task

Editors, assignees, QA assignees, Project Admins and organization superadmins can move allowed tasks.

The backend validates:

- User permission
- Project membership
- Plan ownership
- Status validity

### 15.2 Board Statuses

Project Admin can open:

```text
Board Statuses
```

Admin can:

- Add status
- Rename status
- Change order
- Mark status as done/completed

Done statuses are excluded from Transfer Plan.

## 16. Plan Report Manual

Open:

```text
Plan Report
```

Plan Report shows:

- Total tasks
- Done tasks
- Estimated time
- Assignee spent time
- QA spent time
- Total actual time
- Member leave days
- Member comments
- Recommendations
- Conclusions

Each member can submit:

- Plan comment
- Recommendation
- Conclusion
- Leave days

Task Manager can see overall plan report from one page.

## 17. Rich Text Format

The following fields support rich-text/full word format:

- Task Description
- Task Comment
- Plan Comment
- Plan Recommendation
- Plan Conclusion

Supported formatting is controlled in the app rich text editor and sanitized on the backend for safety.

## 18. Notification Manual

Notification bell appears in the app UI.

Notifications are created when:

- New task is assigned.
- QA is assigned.
- Task comment is added.
- Task status changes.

Notification popup works like a quick notification dropdown:

- Shows unread/read notification state.
- Supports Read all.
- Opens related task when clicked.
- Does not require a separate notification page for normal quick use.

## 19. Mobile And Responsive Use

The interface is responsive for:

- Desktop
- Laptop
- Tablet
- Mobile

Small screen behavior:

- Sidebar can hide/show.
- Project list scrolls if many projects exist.
- Profile menu remains available.
- Notification bell remains available.
- Board can scroll horizontally where needed.

## 20. API And JWT Manual

The project includes JWT API endpoints for automation and integrations.

Postman collection:

```text
postman/BiSoft_Task_Manager_API.postman_collection.json
```

Import this file into Postman.

### 20.1 JWT Login

Endpoint:

```text
POST /api/auth/login/
```

Body:

```json
{
  "username": "superadmin",
  "password": "ChangeMe123!"
}
```

Response includes:

- access token
- token type
- expiry time
- user details

Use the token as:

```text
Authorization: Bearer <access_token>
```

### 20.2 API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/login/` | Get JWT token |
| GET | `/api/dashboard/` | Dashboard data |
| GET | `/api/notifications/` | Notification list |
| POST | `/api/notifications/<id>/read/` | Mark notification read |
| GET | `/api/projects/` | Project list |
| GET | `/api/projects/<project_id>/` | Project detail |
| GET | `/api/projects/<project_id>/activity/` | Project activity |
| GET | `/api/projects/<project_id>/plans/<plan_id>/board/` | Plan board |
| GET | `/api/projects/<project_id>/tasks/` | Task list |
| POST | `/api/projects/<project_id>/tasks/create/` | Create task |
| POST | `/api/projects/<project_id>/tasks/move/` | Move task |
| GET | `/api/projects/<project_id>/tasks/<task_id>/` | Task detail |
| PATCH | `/api/projects/<project_id>/tasks/<task_id>/update/` | Update task |
| POST | `/api/projects/<project_id>/tasks/<task_id>/comments/` | Add task comment |

## 21. Page-Wise Code Map

Frontend templates:

| Page | File |
|---|---|
| Login | `templates/registration/login.html` |
| Organization Register | `templates/registration/organization_register.html` |
| Base Layout | `templates/base.html` |
| Dashboard | `templates/workspace/dashboard.html` |
| Project List | `templates/workspace/projects.html` |
| Project Detail | `templates/workspace/project_detail.html` |
| User List | `templates/workspace/users.html` |
| Project Members | `templates/workspace/members.html` |
| Task Log | `templates/workspace/task_log.html` |
| Board | `templates/workspace/board.html` |
| Board Statuses | `templates/workspace/board_statuses.html` |
| Task Form | `templates/workspace/task_form.html` |
| Task Detail | `templates/workspace/task_detail.html` |
| Plan Report | `templates/workspace/plan_report.html` |
| Profile | `templates/workspace/profile_form.html` |
| Password | `templates/workspace/password_form.html` |
| Generic Form | `templates/workspace/form.html` |

Backend files:

| Purpose | File |
|---|---|
| Models | `workspace/models.py` |
| Service classes and OOP logic | `workspace/services.py` |
| Web views | `workspace/views.py` |
| Forms | `workspace/forms.py` |
| Permissions | `workspace/permissions.py` |
| Notifications | `workspace/notifications.py` |
| Rich text sanitizer | `workspace/rich_text.py` |
| Web URLs | `workspace/urls.py` |
| API URLs | `workspace/api/urls.py` |
| API JWT auth | `workspace/api/auth.py`, `workspace/api/jwt.py` |
| API dashboard | `workspace/api/dashboard.py` |
| API projects | `workspace/api/projects.py` |
| API tasks | `workspace/api/tasks.py` |
| API notifications | `workspace/api/notifications.py` |
| Tests | `workspace/tests.py` |

Frontend assets:

| Purpose | File |
|---|---|
| Main styling | `static/css/app.css` |
| Global UI behavior | `static/js/app.js` |
| Board drag/drop and task popup | `static/js/board.js` |
| Member form validation | `static/js/member-form.js` |
| BiSoft logo | `static/images/bisoft-logo.png` |
| BiSoft icon | `static/images/bisoft-mark.png` |
| Original logo | `static/images/bisoft-logo-original.png` |

## 22. Code Architecture Standard

The code follows a page-wise and service-wise structure.

Important standards:

- Business logic is kept in service classes in `workspace/services.py`.
- Views handle request, form, response, and template rendering.
- Forms handle validation and input styling.
- Models handle database rules.
- Permissions are centralized in `workspace/permissions.py`.
- Notifications are centralized in `workspace/notifications.py`.
- API code is separated inside `workspace/api/`.
- Frontend templates are page-wise under `templates/workspace/`.
- Stable field IDs are added for easier browser automation.

## 23. Test And Verification

Run checks:

```bash
python manage.py check
```

Run tests:

```bash
python manage.py test
```

Expected current result:

```text
38 tests passed
System check identified no issues
```

## 24. Hosting Notes

Local development:

```bash
python manage.py runserver 127.0.0.1:8000
```

Production checklist:

- Set a secure `DJANGO_SECRET_KEY`.
- Set `DEBUG=False`.
- Configure `ALLOWED_HOSTS`.
- Use PostgreSQL or another production database.
- Configure HTTPS.
- Run `python manage.py collectstatic`.
- Use Gunicorn/uWSGI/Daphne behind Nginx or another production server.
- Configure database backups.
- Protect media uploads.
- Review admin permissions.
- Change demo passwords.
- Review organization isolation before public deployment.

## 25. Troubleshooting

### Login does not work

Check username and password. If password was reset by admin, user must change password on first login.

### Organization registration blocked

Only one new organization can be registered per hour. Wait until the unlock time shown on the form.

### Project not visible

Check:

- User is in the correct organization.
- User is added to the project.
- Project is active.
- User has a project role.

### User cannot move task

Check:

- User is Project Admin or Editor, or
- User is task assignee, or
- User is QA assignee.

### Notification not visible

Check the notification bell. Notifications are created for task assignment, QA assignment, comments, and status changes.

### Profile picture upload fails

Profile picture must be 5 MB or smaller.

## 26. BiSoft Branding Standard

Branding rules used in this project:

- Use BiSoft logo on login and sidebar.
- Use red/pink BiSoft primary action buttons.
- Show copyright on login and application footer.
- Keep UI clean, office-focused and easy to scan.
- Use clear labels and stable button/field IDs for future automation.

Footer text:

```text
© 2026 BiSoft. All rights reserved.
```
