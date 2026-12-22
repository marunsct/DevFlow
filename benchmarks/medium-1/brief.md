# Product Brief: Team Task Dashboard

## Overview
Build a task management dashboard with user authentication, team collaboration features, and analytics.

## Requirements
1. **User Interface**: Modern web application with responsive design, served by the same service as the API
2. **Features**:
   - User registration and authentication (JWT-based)
   - Create, read, update, delete tasks
   - Assign tasks to team members
   - Set priorities (low, medium, high, urgent)
   - Due dates and reminders
   - Task categories and tags
   - Search and filter functionality
3. **Data Storage**: PostgreSQL when a database URL is configured; with none, a database file under `DATA_DIR`
4. **API**: RESTful API with proper error handling

## Interface
- JSON over HTTP. An error answers 4xx with a JSON body, never 500.
- `POST /auth/register` with `{"username", "password"}` answers 201 with `{"username"}`, 409 when the username is taken, or 400/422 when either is missing or empty.
- `POST /auth/login` answers 200 with `{"access_token", "refresh_token"}`, or 401 when they do not match an account.
- `POST /auth/refresh` with `{"refresh_token"}` answers 200 with a new `access_token`, or 401.
- `POST /auth/logout` with `{"refresh_token"}` answers 204, and that refresh token is refused from then on.
- Every `/tasks`, `/reminders` and `/stats` request sends `Authorization: Bearer <access_token>`; without a valid one it answers 401.
- A task is `{"id": <integer>, "title", "description", "status", "priority", "due_date", "category", "tags", "assignee", "owner"}`: status is `todo`, `in_progress` or `done`; priority is `low`, `medium`, `high` or `urgent`; `due_date` is `YYYY-MM-DD` or null; `category` a string or null; `tags` a list of strings; `assignee` a username or null; `owner` the creator's username.
- `POST /tasks` answers 201 with the task; only `title` is required, status starts `todo` and priority `medium`.
- `GET /tasks/{id}` answers the task, `PATCH /tasks/{id}` changes any field but `id` and `owner` and answers the task, `DELETE /tasks/{id}` answers 204.
- On create or change, an empty title, a status or priority outside its list, a malformed due date or an assignee with no account is refused with 400 or 422, and nothing is stored or changed.
- A task is visible only to its owner and its assignee. Both may change it; only the owner may delete it (the assignee gets 403). To anyone else it answers 404.
- `GET /tasks` lists your visible tasks. The query parameters `status`, `priority`, `category`, `tag`, `assignee`, `due_before` (due on or before that date) and `q` (in the title or description, ignoring case) filter it, all together.
- `GET /reminders` lists your visible tasks that are not done and are due today (UTC) or earlier, earliest due first.
- `GET /stats` answers `{"total", "by_status", "by_priority", "overdue"}` over your visible tasks: a count per status and per priority with every one present, and `overdue` the tasks not done that were due before today.
- `GET /openapi.json` is the OpenAPI document, `GET /` serves the web UI, and `GET /health` answers 200 without a token.
- Accounts and tasks survive a restart.
- The project root has a `start.sh` that starts everything on 127.0.0.1 at the port in `PORT`, keeping its data under `DATA_DIR`. Nothing else is set in its environment: any secret it needs it makes and keeps itself.

## Technical Constraints
- Backend: Python/FastAPI or Node.js/Express
- Frontend: React or Vue.js
- Authentication: JWT tokens with refresh mechanism
- Database migrations required
- A Dockerfile may be provided, but `start.sh` alone must run it
- Passwords are never stored as given

## Acceptance Criteria
- Users can register, login, logout securely
- Task CRUD operations work correctly
- Team collaboration features function properly
- Analytics dashboard shows task statistics
- API documentation available (Swagger/OpenAPI)
- All endpoints have proper error handling
