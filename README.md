# Friends Church API

The Django backend for the [Friends Church website](https://github.com/Kwanusu/Quaker-Church-Management-System). Each meeting keeps its own membership register, departments, worship calendar and conversations. All meetings share the King James Bible and *Nyimbo Za Injili*.

One person can be Clerk at one church and a member at another. The API checks their role against the church in the request. Django REST Framework serves the HTTP API, and Django Channels handles fellowship chat and the Clerk's live studio.

[Local setup](#local-setup) · [First church](#set-up-a-church) · [API](#api-reference) · [Tests](#testing) · [Deployment](docs/DEPLOYMENT.md)

## Local setup

Use Python 3.13 to match the [Docker image](Dockerfile) and [CI workflow](.github/workflows/checks.yml). Run the commands from the directory containing `manage.py`. A fresh checkout can run with SQLite, an in-memory channel layer and email printed to the terminal.

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

**macOS or Linux**

```sh
python3.13 -m venv .venv
. .venv/bin/activate
test -f .env || cp .env.example .env
```

If PowerShell blocks activation, use `.\.venv\Scripts\python.exe` in place of `python` below. If you already have a working environment, use its interpreter.

Before migrating, check the database settings in [`.env.example`](.env.example) against your local `.env` and shell. **`DATABASE_URL` takes precedence over `POSTGRES_DB`.** Leave both unset for a local `db.sqlite3`. An existing environment may point to a hosted database.

```sh
python -m pip install -r requirements.txt
python manage.py check
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

Open [the health check](http://127.0.0.1:8000/health/) and [the API browser](http://127.0.0.1:8000/api/docs/swagger/). On a fresh database, the directory is empty. You can already browse [66 Bible books](http://127.0.0.1:8000/api/v1/bible/kjv/books/) and [215 hymns](http://127.0.0.1:8000/api/v1/hymnal/songs/). The hymn endpoint returns a paginated list.

## Set up a church

1. Start the [web client](https://github.com/Kwanusu/Quaker-Church-Management-System#local-setup) in a second terminal.
2. In a shell with the backend environment active, create a local reviewer with `python manage.py platform add-admin --email reviewer@example.org --set-password`.
3. Submit a [church request](http://localhost:5173/request-onboarding) using a different email address for the first Clerk.
4. Sign in as the reviewer, open the [admin dashboard](http://localhost:5173/admin-dashboard) and approve the request.
5. Open the invitation in a separate browser profile. With `EMAIL_HOST` empty, the development server prints the link in its terminal. Accept it as the Clerk, add worship times and publish the church.

A church in setup is visible to its members. Anonymous requests return `404` until publication. To test this boundary, open the same church URL in the Clerk's browser and a signed-out window.

### Access and responsibilities

| Role | Scope |
| --- | --- |
| Visitor | Published churches, public schedules and queries, Bible and hymnal |
| Attender | A church affiliation. Department membership can grant access to that department's room. |
| Member | Church fellowship rooms, subject to email verification and room permissions |
| Recording Clerk | Membership work, church-owned hymn books and songs, and announcements |
| Clerk | Church settings, departments, worship, weekly queries, publication and live studio |
| Platform administrator | Onboarding and account support across churches through the website dashboard |
| System administrator | Django administration at `/admin/`, including management of platform administrators |

Use `python manage.py createsuperuser` for Django administration. See [platform administration](docs/PLATFORM_ADMINS.md) and [members and departments](docs/MEMBERS_AND_DEPARTMENTS.md) for delegation and account management.

## API reference

[OpenAPI schema](http://127.0.0.1:8000/api/schema/) · [Swagger UI](http://127.0.0.1:8000/api/docs/swagger/) · [ReDoc](http://127.0.0.1:8000/api/docs/redoc/)

The following paths are relative to `/api/v1/`. Replace `{slug}` with a church's subdomain label. Protected HTTP requests use `Authorization: Bearer <access-token>`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `churches/` | Search the published directory with `?q=` |
| GET | `churches/{slug}/` | Church details and the caller's role |
| GET | `churches/{slug}/schedules/upcoming/` | Worship and events in progress or coming up |
| GET | `churches/{slug}/queries/active/` | The current query. An empty response is valid. |
| GET | `hymnal/songs/?search=23` | Search the public collection by number or text |
| GET | `churches/{slug}/songs/` | Church-owned songs, global hymns and enabled catalog books |
| GET | `bible/kjv/books/` | Book names, slugs and chapter counts |
| POST | `onboarding/requests/` | Request a church site |
| POST | `auth/login/`, `auth/refresh/`, `auth/logout/` | Obtain, rotate and revoke session credentials |

### WebSockets

Connect to `/ws/chat/{church}/{room}/` for messages or `/ws/stream/{church}/` for the Clerk's studio. Use WSS in production. The browser origin must be allowed by the server.

Send the following JSON as the first frame within five seconds. Keep tokens out of URLs and logs.

```json
{"action": "authenticate", "access": "<access-token>"}
```

Wait for `{"type":"authenticated"}`. When the server sends `{"type":"renew"}`, obtain a fresh access token for the same account and repeat the authentication frame. The studio also sends a `ready` event with its availability. See [socket authentication](meeting/middleware.py), [chat](meeting/consumers.py) and [streaming](meeting/streaming.py).

## Data and maintenance

The [Bible migration](bible/migrations/0002_load_kjv.py) and [hymnal migration](meeting/migrations/0014_global_hymnal.py) load the bundled collections. Changing the database connection does not transfer church records, uploaded files or local edits. Back up the source and verify the destination before switching environments.

| Command | When to run it |
| --- | --- |
| `python manage.py load_bible` | Load the bundled KJV if absent |
| `python manage.py import_hymns --restore-missing` | Fill missing hymn numbers while preserving existing lyrics |
| `python manage.py import_hymns --help` | Review options before importing another book. The standard import updates matching numbers. |
| `python manage.py send_worship_reminders` | Schedule hourly to send reminders for published worship within the next 24 hours |
| `python manage.py flushexpiredtokens` | Periodically remove expired JWT records |

## Testing

Use a development database. Django creates a separate test database, so a PostgreSQL test role needs permission to create one.

```sh
python manage.py makemigrations --check --dry-run
python manage.py test --noinput
```

For a change to church visibility or shared content, start with `python manage.py test churches.test_tenancy onboarding.tests meeting.test_catalog`. Include a second church in permission tests. A successful request from the owner alone cannot demonstrate isolation.

## Deployment

The [deployment guide](docs/DEPLOYMENT.md) covers the Render API, Redis, Supabase PostgreSQL and Storage, and the Cloudflare frontend. The [Render blueprint](render.yaml) tracks `prod`. The [startup script](start.sh) applies migrations before starting Daphne.

- Check [production validation](quaker_church_mangement_system/production.py) and run `python manage.py check --deploy` with the target environment. Use distinct Django and field encryption keys. Retain the field key when restoring encrypted stream credentials.
- Set the frontend URL and allowed origins to the actual website. Match `TENANT_BASE_DOMAIN` with the frontend's `VITE_TENANT_BASE_DOMAIN`.
- Configure Redis for shared chat delivery across workers. Browser broadcasting requires FFmpeg. See [email, Google sign-in and streaming](docs/SETUP_EMAIL_GOOGLE_STREAMING.md).
- Verify `/health/`, a Clerk invitation, an uploaded image and a chat exchange from two browsers. The health endpoint checks the database and configured Redis connection. Email, storage and video need separate checks.

## Contributing

Include the affected church role, reproduction steps and test coverage in the pull request. For API changes, describe the client impact and migration order. Remove member details, invitation links, tokens and stream keys from examples and logs.

## License

MIT License.
