# Version 2 security, release, and rollback runbook

Version 2 adds local administrator-created accounts, server-side sessions, four roles, scoped student access, courses, enrollments, grade details, security activity, readiness probes, and staged releases. Version 1 student columns and `/api/v1` route names remain intact.

## Authentication in plain language

The browser submits an email and password to FastAPI. FastAPI verifies the salted `scrypt` password hash and creates a random session. The browser receives an `HttpOnly` session cookie, so JavaScript cannot read the credential. A separate CSRF cookie must match the `X-CSRF-Token` header for every state-changing request. Logout revokes the database session.

Production cookies are `Secure` and `SameSite=Lax`. Raw passwords, session tokens, and CSRF tokens are not stored in the database or audit log. Login attempts are throttled to five failures per account and client address in five minutes per application replica.

## Permission matrix

| Action | Admin | Teacher | Student | Parent |
|---|---:|---:|---:|---:|
| Create/disable accounts | Yes | No | No | No |
| Create/update/delete students | Yes | No | No | No |
| View students | All | Assigned | Own record | Linked children |
| Create courses / assign teacher | Yes | No | No | No |
| View courses | All | Own courses | Enrolled | Children's courses |
| Enroll students | Yes | Own course and assigned student | No | No |
| Add grade details | Yes | Own course and assigned student | No | No |
| View grade details | All | Assigned | Own | Linked children |
| View security activity | Yes | No | No | No |

All restrictions are enforced by FastAPI. The React interface also hides controls that a role cannot use, but hiding a button is not treated as a security control.

## Additive migration

`20260813_0002` adds `users`, `user_sessions`, teacher/parent links, `courses`, `enrollments`, `grade_details`, and `audit_events`. It does not alter or delete Version 1 student fields, so the Version 1 application can continue using the migrated database.

Test before deployment:

```bash
alembic upgrade head
alembic downgrade 20260802_0001
alembic upgrade head
pytest -ra
```

The downgrade deletes all Version 2 account, academic, and audit data. It is suitable only for a disposable migration test. Never run it automatically in production. Application rollback should leave the additive schema in place.

## Create the first administrator

After migrating a new staging database:

```bash
python scripts/create_admin.py --email administrator@example.edu
```

The command prompts without echoing the password. Automation may provide `ADMIN_INITIAL_PASSWORD` through a protected secret, but it must not place the value in a workflow, command argument, repository file, or log. Administrators create all later accounts from **User accounts**.

## Staging infrastructure

Deploy `infra/main.bicep` into a separate staging resource group with a staging-specific prefix. This creates a separate Container App, registry, and PostgreSQL server rather than testing migrations against production. Configure a protected `staging` GitHub environment with:

- OIDC secrets: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`
- Variables: `AZURE_RESOURCE_GROUP`, `AZURE_ACR_NAME`, `AZURE_PORTAL_APP_NAME`

Configure the same names in the protected `production` environment, with production values and required reviewers. Apply the Bicep update to enable multiple revisions and startup/liveness/readiness probes before the first Version 2 release.

## Release procedure

1. Confirm `v1.0.0`, the exact V1 image digest, ACR retention, and the PostgreSQL restore window.
2. Restore PostgreSQL to a separate server and prove the backup is usable.
3. Run both CI workflows and the migration cycle.
4. Run **Version 2 Release** with target `staging`, an RC version, and an exact frontend commit SHA.
5. The workflow builds one unified image, labels both repository SHAs, scans it, pushes immutable tags, records the digest, deploys a zero-traffic candidate, checks `/ready`, `/version`, and `/`, then shifts traffic.
6. Create the initial staging administrator and run role-based browser smoke tests.
7. Perform a staging rollback drill.
8. Tag the approved commits and run the same workflow for `production`. The protected production environment must require approval.

Useful endpoints:

- `/live`: process liveness only
- `/ready`: application and database readiness
- `/version`: semantic release and backend commit, without secrets
- `/health`: backward-compatible V1 health endpoint

## Rollback triggers

Rollback application traffic when readiness repeatedly fails, login fails, database connectivity fails, a critical smoke test fails, severe unauthorized access is found, or the agreed error threshold is exceeded.

## Manual application rollback

List revisions and identify the recorded known-good revision:

```bash
az containerapp revision list --name "$APP_NAME" --resource-group "$RESOURCE_GROUP" --output table
```

Activate it and send it all traffic:

```bash
az containerapp revision activate --name "$APP_NAME" --resource-group "$RESOURCE_GROUP" --revision "$V1_REVISION"
az containerapp ingress traffic set --name "$APP_NAME" --resource-group "$RESOURCE_GROUP" --revision-weight "$V1_REVISION=100"
```

The **Roll Back Container App** manual workflow performs these checks with protected environment approval. It verifies that the exact revision exists before changing traffic, then checks readiness and the portal. Preserve the failed revision and logs for diagnosis.

Post-rollback checks:

1. `/`, `/health`, and the V1 student CRUD flow work.
2. Database connectivity works.
3. The active image/revision matches the recorded V1 artifact.
4. Version 2 logs and audit data remain available.
5. Record the reason, time, operator, revision, image digest, and verification results.

Do not downgrade the database during application rollback. Because the migration is additive, V1 can operate while the Version 2 tables remain. If a migration itself fails, stop the candidate, keep traffic on V1, preserve logs, and restore production PostgreSQL to a new server only after assessing whether the failed transaction changed data.
