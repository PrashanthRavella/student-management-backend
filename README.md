# Prashanth — Student Management Portal API

FastAPI backend for a professional, beginner-friendly student CRUD portal. It provides validation, safe search/filter/sort/pagination, summary reporting, PostgreSQL persistence, migrations, seed data, tests, Docker, and CI.

## Features

- Secure administrator-created local accounts with revocable cookie sessions and CSRF protection
- Admin, Teacher, Student, and Parent authorization with record-level access rules
- Courses, enrollments, grade details, and security activity history
- Create, read, replace, and delete student records
- Unique student ID and email enforcement with HTTP 409 responses
- Case-insensitive search by name, ID, or email
- Department/status filters and allow-listed sorting
- Pagination metadata and dashboard counts
- Pydantic validation, 404 handling, CORS, OpenAPI docs, and health check
- Alembic migration and idempotent 15-record seed script
- Isolated Pytest suite; Ruff lint and format checks

## Technology and architecture

Python 3.10+, FastAPI, Pydantic 2, SQLAlchemy 2, PostgreSQL, psycopg 3, Alembic, Uvicorn, HTTPX, Pytest, and Ruff.

```mermaid
flowchart LR
  C[React client] -->|JSON /api/v1| R[FastAPI routes]
  R --> S[Service rules]
  S --> Q[Repository queries]
  Q --> D[(PostgreSQL)]
  A[Alembic migrations] --> D
```

Routes translate HTTP, services own application rules/transactions, and repositories own SQLAlchemy queries. This separation makes each layer easier to understand and test.

## Folder structure

```text
app/
├── api/routes/       # health, students, dashboard endpoints
├── core/             # environment settings and database session
├── models/           # SQLAlchemy Student table model
├── repositories/     # database queries
├── schemas/          # Pydantic request/response contracts
└── services/         # uniqueness, 404, and transaction rules
alembic/              # migration environment and revisions
scripts/              # idempotent sample-data seed
tests/                # isolated API tests
```

## Prerequisites

- Python 3.10 or later
- Docker Engine/Desktop with Docker Compose (recommended for PostgreSQL)
- Git

## Local setup

```bash
cp .env.example .env
# Edit .env and replace change_me_local_only with a private local password.
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
docker compose up -d db
alembic upgrade head
python scripts/create_admin.py --email administrator@example.edu
python scripts/seed_students.py
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000/docs`; the health endpoint is `http://localhost:8000/health`.

The administrator creation command securely prompts for the initial password. Accounts are not self-registered. See [the Version 2 runbook](docs/VERSION_2_RUNBOOK.md) for the permission matrix, authentication design, staging release, and rollback procedure.

### Environment variables

| Variable | Purpose | Example |
| --- | --- | --- |
| `DATABASE_URL` | SQLAlchemy PostgreSQL connection | `postgresql+psycopg://user:password@localhost:5432/student_management` |
| `CORS_ORIGINS` | Comma-separated trusted frontend origins | `http://localhost:5173` |
| `APP_NAME` | OpenAPI title | `Prashanth — Student Management Portal API` |
| `APP_ENV` | Environment label | `development` |

`.env` is ignored by Git. `.env.example` contains placeholders only.

## Database, migration, and seed commands

```bash
docker compose up -d db       # Start PostgreSQL with a persistent named volume
docker compose ps             # Check container health
alembic current               # Show the applied revision
alembic upgrade head          # Apply all migrations
alembic revision --autogenerate -m "describe change"  # Create a future migration
python scripts/seed_students.py                       # Safe to repeat
```

Do not run `docker compose down -v` unless you deliberately want to delete local database data.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Process health |
| GET/POST | `/api/v1/students` | Paginated list / create |
| GET/PUT/DELETE | `/api/v1/students/{id}` | Read / replace / delete |
| GET | `/api/v1/dashboard/summary` | Dashboard totals |

List parameters: `search`, `department`, `status`, `sort_by`, `sort_order`, `page`, and `page_size`. Interactive examples and schemas are generated at `/docs` (Swagger) and `/redoc`.

## Test and lint

```bash
pytest -ra
ruff check .
ruff format --check .
```

Local tests default to a temporary SQLite file and never connect to the development database. Set `TEST_DATABASE_URL` only to a dedicated disposable PostgreSQL test database. CI supplies its own PostgreSQL service.

## Docker

Run PostgreSQL, the API, and the companion frontend:

```bash
docker compose up --build
docker compose exec api python scripts/seed_students.py
```

Open the portal at `http://localhost:5173` and the API docs at `http://localhost:8000/docs`. The API image runs migrations before starting, runs as a non-root user, and includes an HTTP health check. PostgreSQL data lives in the `student_postgres_data` named volume.

## CI

`.github/workflows/backend-ci.yml` runs on pull requests and pushes to `main`. It caches pip packages, starts an isolated PostgreSQL service, installs dependencies, checks Ruff, runs Alembic, and executes Pytest. After successful `main` CI, `backend-cd.yml` builds an immutable image in Azure Container Registry and updates Azure Container Apps. Azure authentication uses GitHub OIDC rather than a stored client secret.

## Azure deployment

Azure resources are declared in `infra/main.bicep`: Azure Container Registry, one unified portal Container App, and Azure Database for PostgreSQL Flexible Server 17. See `infra/README.md` for the required GitHub environment secrets, repository variables, OIDC trust, Azure roles, initial infrastructure run, security limitations, and deployment order.

The database connection string is stored as a Container Apps secret and is never written to source control or workflow logs. The container applies Alembic migrations before starting Uvicorn. The production health check is `GET /health`.

## Troubleshooting

- **Settings validation error:** create `.env` from `.env.example` and set `DATABASE_URL`.
- **Database connection refused:** run `docker compose ps`; wait for the database to become healthy.
- **Password authentication failed:** ensure `.env` values match the existing PostgreSQL volume. Changing variables does not rewrite an already-created database user.
- **Table does not exist:** activate the virtual environment and run `alembic upgrade head`.
- **Frontend CORS error:** add its exact origin to `CORS_ORIGINS`, comma-separated, then restart the API.
- **Port already used:** stop the conflicting program or start Uvicorn with another port.

## Future improvements

Authentication and roles, courses, grades, attendance, audit history, import/export, richer reporting, and provider-specific CD are intentionally deferred beyond version 1.
