# Backend agent guide

## Purpose

FastAPI REST API and PostgreSQL persistence for the Student Management Portal.

## Important paths

- `app/api`: HTTP routes and dependencies
- `app/services`: business rules and transaction handling
- `app/repositories`: SQLAlchemy queries
- `app/models` and `app/schemas`: database and API models
- `alembic`: versioned database migrations
- `tests`: isolated API tests

## Commands

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
alembic upgrade head
python scripts/seed_students.py
uvicorn app.main:app --reload
ruff check . && ruff format --check .
pytest -ra
```

## Conventions and definition of done

Use Python type hints, keep routes thin, enforce rules in services, and keep SQL in repositories. Add an Alembic migration for every schema change. A change is done when Ruff passes, tests cover behavior and pass, API errors are safe, and documentation is updated.

## Security and Git

Never commit `.env`, passwords, tokens, stack traces, or personal student data. Use allow-lists for user-controlled query choices. Do not alter production data, commit, force-push, or create remotes without the owner's approval.

