# Leaveflow | Employee Leave Management System

A two-application Flask project for employees to submit and track leave requests and for administrators to review and decide them. The browser talks only to the client app; the client app keeps the API token in a server-side session and calls the REST API on the user's behalf.

## Project Layout

```text
api_app/                 Flask REST API, SQLAlchemy models, JWT auth, cache, API tests
client_app/              Separate Flask UI, templates, jQuery AJAX, session proxy, client tests
requirements-dev.txt     Shared pytest dependency
pytest.ini               Root-level test discovery
.env.example             Local configuration template (never use its placeholders as real secrets)
docs/evidence/           Run screenshots, test output and demo video
```

The database has exactly two core business tables: `employees` and `leave_requests`. An employee has many requests, and every request belongs to one employee. Roles are stored on `Employee`; there is no separate role table.

## Prerequisites

- Python 3.8 or newer
- Git
- A browser with internet access for the Google Fonts and jQuery CDN assets (the application itself runs locally)

## Install and Configure

Run these commands from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r api_app/requirements.txt -r client_app/requirements.txt -r requirements-dev.txt
cp .env.example .env
```

Edit `.env` and replace every `replace-with-...` value with a new, private value. Use different random values for `API_SECRET_KEY`, `JWT_SECRET_KEY`, and `CLIENT_SECRET_KEY`. For example, generate a value with `python -c 'import secrets; print(secrets.token_hex(32))'` and paste it into the local `.env`. The `.env` file is ignored by Git. `COOKIE_SECURE=false` is for localhost HTTP only; set it to `true` behind HTTPS.

Set `ADMIN_NAME`, `ADMIN_EMAIL`, and `ADMIN_PASSWORD` before initializing the database. To also create an employee for a demo, set `EMPLOYEE_NAME`, `EMPLOYEE_EMAIL`, and `EMPLOYEE_PASSWORD`. These credentials are read from the ignored `.env`; do not commit them or real user data.

Create the SQLite database and initial accounts:

```bash
python -m api_app.init_db
```

This creates the tables and hashes account passwords with Werkzeug. Re-running it does not overwrite existing accounts. No real credentials or database are included in this repository.

## Run Both Applications

Open two terminals in the repository root and activate `.venv` in each.

Terminal 1, REST API:

```bash
python -m api_app.run
```

The API listens at `http://127.0.0.1:5001`.

Terminal 2, browser client:

```bash
python -m client_app.run
```

Open `http://127.0.0.1:5000`. The client listens at port `5000`, sends server-side HTTP requests to the API at port `5001`, and stores the access token in Flask-Session's filesystem-backed session store. The browser never receives the API token. The client uses CSRF-protected state-changing routes and sends the CSRF token in the `X-CSRFToken` AJAX header.

For deployment, use HTTPS, set `COOKIE_SECURE=true`, use separate strong secrets, and replace the local filesystem session/cache stores with shared production services such as Redis. HTTP and SimpleCache are intended for local evaluation only.

## API Endpoints

All API bodies are JSON. Protected endpoints require `Authorization: Bearer <access-token>`; obtain the token by signing in through the API. The browser-facing app does not expose this token.

| Method | Endpoint | Access | Behavior |
| --- | --- | --- | --- |
| `POST` | `/api/auth/login` | Public | Check password hash and return short-lived access token plus minimal identity |
| `GET` | `/api/auth/me` | Authenticated | Return current identity and role |
| `GET` | `/api/leaves` | Admin / Employee | Admin sees all; employee sees only their own. Optional `status`, `employee_id`, `from_date`, and `to_date` filters |
| `POST` | `/api/leaves` | Employee | Create a Pending request; status/admin comment are not accepted from the employee |
| `GET` | `/api/leaves/<id>` | Admin / Owner | Read a request; inaccessible employee records return 404 |
| `PUT`, `PATCH` | `/api/leaves/<id>` | Owner | Edit permitted fields while Pending |
| `DELETE` | `/api/leaves/<id>` | Owner | Cancel a Pending request |
| `PATCH` | `/api/leaves/<id>/decision` | Admin | Approve or reject a Pending request, optionally with a comment |

Expected validation/permission errors return JSON with `400`, `401`, `403`, or `404`. Unexpected errors are logged server-side and return a safe `500` message. API access tokens expire after 30 minutes. Only Pending requests can be edited, cancelled, or decided.

## Caching and Logs

`GET /api/leaves` uses Flask-Caching's local SimpleCache with a 20-second TTL. The cache key includes role, employee ID, and query filters, so employee data is isolated. Create, update, cancel, approve, and reject operations clear the cache. API responses expose `X-Cache: MISS` and `X-Cache: HIT` for an easy demonstration. Login responses and tokens are never cached.

Both applications emit JSON-formatted logs to standard output. API logs include authentication, denied ownership/role actions, leave activity, cache reads, and unexpected errors. Passwords, password hashes, JWTs, cookies, and secret values are not logged. Retain deployment logs using the process manager or centralized logging service; local logs are console-only.

## Automated Tests

Tests use pytest and Flask's test client. API tests create an isolated SQLite database under pytest's temporary directory and clean it up after each test. Client route tests use a separate filesystem session store and do not require either development server to be started.

```bash
pytest -v
```

The suite currently has 21 tests covering login success/failure, hashed passwords, two-table relationships, create/list/read/update/delete, input/date validation, employee ownership and role restrictions, admin decisions and state transitions, cache hit/invalidation, client redirects, CSRF, server-side token storage, and logout. See [the recorded test result](docs/evidence/test-results.txt).

## Evidence

The checked-in evidence folder contains the actual browser captures, sanitized logs, test run and a short workflow recording.

**Login screen, desktop**

![Leaveflow login screen on desktop](docs/evidence/login.png)

**Login screen, mobile**

![Leaveflow login screen on mobile](docs/evidence/mobile-login.png)

**Employee request submitted**

![Employee dashboard showing a submitted pending request](docs/evidence/employee-workflow.png)

**Employee dashboard, mobile**

![Employee leave dashboard on a mobile viewport](docs/evidence/mobile-dashboard.png)

**Administrator approval completed**

![Administrator dashboard showing the approved request](docs/evidence/admin-workflow.png)

**Cache hit before mutation**

![Administrator list served from cache](docs/evidence/cache-hit.png)

**Fresh cache read after approval**

![Administrator list refreshed after the decision](docs/evidence/cache-invalidation.png)

**Git log graph, captured from the terminal**

![Terminal screenshot of git log --graph](docs/evidence/git-history-terminal.png)

**Sanitized structured application logs**

![JSON application event logs](docs/evidence/logs.png)

**Pytest run, captured from the terminal**

![Terminal screenshot of the verbose pytest run showing 21 passing cases](docs/evidence/pytest-terminal.png)

**Workflow video:** [Watch the employee-to-admin demo](docs/evidence/leaveflow-demo.webm)

**Automated test result:** [21 passing pytest cases](docs/evidence/test-results.txt)

Recreate the evidence with Google Chrome or Chromium installed:

```bash
pip install -r requirements-dev.txt
playwright install ffmpeg
python scripts/capture_evidence.py
```

The capture script starts both apps on temporary ports, uses a disposable SQLite database and random demo passwords, and writes only synthetic evidence under `docs/evidence/`. It does not read or modify `.env` or the normal development database.

## Additional Work Beyond the Assignment

- Compact dynamic-island-style status indicator that expands after request submissions and decisions.
- Animated CSS paper-plane and request-note artwork, an approval confetti burst, reduced-motion support, and responsive layout.
- Safe DOM rendering with jQuery `.text()` for API-provided values, duplicate-submit prevention, status filters, and loading/success/error feedback.
- Explicit cache hit/miss response headers and a repeatable cache invalidation test.
- JSON event logs for both Flask processes and a local account initializer that never stores demo credentials in source control.

## Git History

The repo is organized into small implementation milestones. To review it in a graph:

```bash
git log --graph --oneline --decorate --all
```

The screenshot above is generated from the actual local commit history. GitHub hosting is not configured in this workspace; after creating an authenticated GitHub repository, add it as `origin` and push the `main` branch.
