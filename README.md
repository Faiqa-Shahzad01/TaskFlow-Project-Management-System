# TaskFlow — Project Management Workspace

TaskFlow is a full-stack task management application built with **Python, FastAPI, SQLAlchemy, SQLite, HTML, CSS, and vanilla JavaScript**. It gives an individual user a focused workspace to organise tasks, prioritise work, track due dates, and see progress in a Kanban board or list.

<p align="center">
  <img src="frontend/static/taskflow-logo.png" alt="TaskFlow logo" width="150">
</p>

## Interface

The refreshed interface includes a responsive sign-in experience, a productivity overview, a Kanban workspace, and a compact list view. The logo and UI assets are stored locally in `frontend/static/`; no paid design or UI service is required.

## Features

### Task management
- Create, edit, complete, reopen, and delete tasks.
- Set title, description, priority, status, tag, and due date.
- Move tasks between **To do**, **In progress**, and **Completed** with drag and drop.
- Switch between Kanban board and list views.
- Search titles, descriptions, and tags.
- Filter by status, priority, tag, due today, and overdue tasks.
- Sort by board order, due date, priority, newest, or oldest.

### Dashboard and productivity
- Live task totals, active tasks, completed tasks, and overdue count.
- Completion-rate ring and status breakdown.
- Upcoming deadline preview.
- CSV export of the signed-in user's tasks.
- Keyboard shortcuts: `N` creates a task, `/` focuses search, and `Esc` closes dialogs.
- Responsive layout for desktop, tablet, and mobile screens.

### Accounts and privacy
- User registration and sign-in.
- Signed HMAC-SHA256 bearer tokens with expiry and signature verification.
- PBKDF2-HMAC-SHA256 password hashing for new accounts.
- Existing legacy salted SHA-256 password hashes are verified and upgraded at the next successful login.
- Every task query is scoped to the authenticated owner.
- A local secret key is generated and persisted automatically for development. Production mode requires an explicit `SECRET_KEY`.

## Technology stack

| Layer | Technology |
|---|---|
| API | FastAPI |
| Data validation | Pydantic v2 |
| ORM | SQLAlchemy 2 |
| Local database | SQLite |
| Optional hosted database | PostgreSQL via psycopg |
| Authentication | Signed HMAC token + PBKDF2 password hashes |
| Frontend | HTML5, CSS3, vanilla JavaScript |
| Server | Uvicorn |

No paid API, AI service, or subscription is required for local use.

## Project structure

```text
TaskFlow-Project-Management-System/
├── api/
│   └── index.py                 # Serverless entry point (shares the same app)
├── backend/
│   ├── config.py                # Environment and secret-key configuration
│   ├── database.py              # SQLAlchemy engine and sessions
│   ├── auth.py                  # Password hashing and signed tokens
│   ├── main.py                  # FastAPI application
│   ├── models.py                # User and Task models
│   └── routes/
│       ├── users.py             # Registration, login, profile
│       └── tasks.py             # Task CRUD, stats, CSV export
├── frontend/
│   ├── login.html
│   ├── dashboard.html
│   └── static/
│       ├── taskflow-logo.png
│       ├── login.css
│       ├── login.js
│       ├── dashboard.css
│       └── dashboard.js
├── tests/
├── docs/
├── instance/                    # Local database and development key (ignored by Git)
├── .env.example
├── requirements.txt
├── requirements-dev.txt
├── RUN_TASKFLOW.ps1
└── vercel.json
```

## Run locally on Windows

### 1. Requirements

- Python 3.10 or newer
- PowerShell
- Internet connection for the first dependency installation

### 2. One-command startup

Open PowerShell in the project root and run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\RUN_TASKFLOW.ps1
```

The script creates `.venv` if it does not exist, installs the open-source requirements, and starts the development server.

### 3. Open the application

- App: <http://127.0.0.1:8000>
- API health: <http://127.0.0.1:8000/api/health>
- Interactive API docs: <http://127.0.0.1:8000/docs>

To stop the server, press `Ctrl+C` in the terminal.

### Apply this upgrade to an existing TaskFlow folder

After extracting the delivered ZIP, open PowerShell in the extracted `TaskFlow-Professional` folder and run:

```powershell
.\APPLY_TASKFLOW_UPDATE.ps1 -TargetPath "$HOME\OneDrive\Desktop\Task flow\Task-Management-Application_TaskFlow"
```

The script replaces application source files while preserving the target folder's `.git`, virtual environments, `.env`, and local `instance` database/secret files.

### Manual startup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

## Configuration

The app works locally without creating a `.env` file. On first run it creates `instance/.secret_key`, which must remain private and is excluded from Git.

For customised configuration, copy `.env.example` to `.env` and set values:

```env
APP_ENV=development
SECRET_KEY=replace-with-a-long-random-secret
DATABASE_URL=sqlite:///./instance/taskflow.db
CORS_ORIGINS=
TOKEN_TTL_SECONDS=604800
```

`DATABASE_URL` may point to PostgreSQL for a persistent hosted database. When using PostgreSQL, install the included `psycopg[binary]` dependency and set a secure `SECRET_KEY`.

> **Serverless deployment note:** SQLite files on serverless instances may be temporary and are not a reliable persistent production database. For a deployed multi-user instance, configure a managed persistent PostgreSQL database and set `DATABASE_URL`, `SECRET_KEY`, and `APP_ENV=production` in the hosting provider's environment settings. Never commit `.env` or a real secret key.

## API overview

All task endpoints require `Authorization: Bearer <token>`.

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/auth/register` | Create an account |
| `POST` | `/api/auth/login` | Sign in and receive a token |
| `GET` | `/api/auth/me` | Get the current profile |
| `GET` | `/api/tasks/` | List tasks; optional status, priority, and tag filters |
| `POST` | `/api/tasks/` | Create a task |
| `PUT` | `/api/tasks/{id}` | Update task fields, including clearing a due date |
| `DELETE` | `/api/tasks/{id}` | Delete a task |
| `GET` | `/api/tasks/stats/summary` | Dashboard metrics |
| `GET` | `/api/tasks/export.csv` | Export the current user's tasks |
| `GET` | `/api/health` | Health check |

## Run tests

```powershell
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

The tests cover token signature validation, password hashing, account registration/login, task validation, ownership isolation, status/completion synchronisation, due-date clearing, dashboard stats, and CSV export.

## Design and behaviour notes

- The app is a personal task workspace. It does not claim to implement team assignment, shared projects, or real-time collaboration.
- A completed status and the completion flag are kept in sync by the API.
- Clearing a due date with `null` is supported.
- Task IDs are always queried together with the authenticated user's ID to prevent cross-account access.
- Scores or automatic hiring decisions are not part of this project.

## License

MIT. See [LICENSE](LICENSE).

## Author

**Faiqa Shahzad**  
GitHub: <https://github.com/Faiqa-Shahzad01>

---

# 📸 Application Screenshots

## Dashboard Overview
![TaskFlow Dashboard](screenshots/dashboard-overview.png)

## Upcoming Deadlines
![Upcoming Deadlines](screenshots/upcoming-deadlines.png)

## Workspace Status
![Workspace Status](screenshots/workspace-status.png)

## Workspace Tags
![Workspace Tags](screenshots/workspace-tags.png)

## Kanban Task Organizer
![Task Organizer](screenshots/task-organizer.png)

## Task List
![Task List](screenshots/task-list.png)

## Login
![Login Page](screenshots/login.png)

## Registration
![Registration Page](screenshots/register.png)

