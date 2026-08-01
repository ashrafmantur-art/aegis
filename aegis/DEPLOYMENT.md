# Deploying AI Based Malware Detection

This covers taking the project from `docker compose up` on a laptop to a
real server. For local development, see the main [README](README.md)
instead -- this document is production-specific.

## 1. Prerequisites

- A server (VM, droplet, etc.) with Docker and the Docker Compose plugin
  installed.
- A domain name (for TLS -- you can skip this and use bare IP + HTTP, but
  you should not run real user accounts over plain HTTP).
- An SMTP provider if you want real password-reset/scan-alert emails
  instead of them being logged to the container's stdout (see `.env.example`'s
  `SMTP_*` settings). Any provider works (SendGrid, Postmark, AWS SES,
  even a Gmail app password for low volume).

## 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and set, at minimum:

| Variable | Why it matters in production |
|---|---|
| `SECRET_KEY` | Signs every JWT (login sessions *and* password-reset tokens). Generate with `python -c "import secrets; print(secrets.token_urlsafe(64))"`. Rotating this invalidates every logged-in session and every in-flight reset link. |
| `POSTGRES_PASSWORD` | Don't ship the placeholder. |
| `ENVIRONMENT` | Set to `production`. This disables the dev-convenience `create_all()` in `app/main.py` (migrations become the only way the schema changes) and switches logging to structured JSON (see `app/core/logging_config.py`). |
| `CORS_ORIGINS` | Your real frontend origin(s), comma-separated. Wildcards are not supported on purpose. |
| `FRONTEND_URL` | Used to build links inside emails (password reset, high-risk scan alerts). |
| `NEXT_PUBLIC_API_URL` | The backend's public origin, e.g. `https://api.your-domain.com`. Baked into the frontend at build time (see `docker-compose.prod.yml`), not read at runtime -- changing it means rebuilding the frontend image. |
| `SMTP_*` | Leave `SMTP_HOST` blank to keep the console-logging fallback (fine for a demo; not fine for real users who need real password-reset emails). |

`RATE_LIMIT_*` and `ALLOWED_EXTENSIONS`/`YARA_RULES_DIR` have sensible
defaults (see `app/core/config.py`) and rarely need changing.

## 3. Build and start

```bash
docker compose -f docker-compose.prod.yml --env-file .env up --build -d
```

This starts `db`, `redis`, `backend`, `celery_worker`, and `frontend`,
each built from the multi-stage `Dockerfile.prod` (backend/frontend) --
no dev tooling, no bind-mounted source, non-root users. Ports are bound
to `127.0.0.1` only; see step 5 for exposing them publicly.

Do **not** combine this with `docker-compose.yml` via `-f` flags for both
files -- see the comment at the top of `docker-compose.prod.yml` for why.

## 4. Run database migrations

The dev setup auto-creates tables on startup for convenience; production
does not (see the `ENVIRONMENT` check in `app/main.py`). Run migrations
explicitly, once, after the containers are up:

```bash
docker compose -f docker-compose.prod.yml exec backend alembic upgrade head
```

For future schema changes: edit the models, then

```bash
docker compose -f docker-compose.prod.yml exec backend \
  alembic revision --autogenerate -m "describe the change"
# review the generated file in backend/alembic/versions/, then:
docker compose -f docker-compose.prod.yml exec backend alembic upgrade head
```

## 5. Create the first admin user

There's no self-service "become an admin" endpoint (see
`app/api/v1/admin.py`'s docstring) -- by design, the first admin has to
be granted directly:

```bash
# 1. Register a normal account through the app first, then:
docker compose -f docker-compose.prod.yml exec db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -c "UPDATE users SET role = 'admin' WHERE email = 'you@example.com';"
```

Every admin after that can be promoted from the Admin panel itself
(`PATCH /api/v1/admin/users/{id}`).

## 6. Put a reverse proxy in front (TLS)

The compose file binds `backend` and `frontend` to `127.0.0.1` on the
host specifically so nothing is reachable except through a proxy you
control. [Caddy](https://caddyserver.com/) is the least fuss (automatic
HTTPS via Let's Encrypt, ~10-line config):

```caddyfile
your-domain.com {
    reverse_proxy /api/* localhost:8000
    reverse_proxy /* localhost:3000
}
```

Nginx or Traefik work identically in spirit if you already run one of
those.

## 7. Verify it's healthy

```bash
curl https://your-domain.com/api/health
curl https://your-domain.com/api/health/ready   # checks DB, Redis, and ML model status
```

`/health/ready` (see `app/main.py`) is the one worth wiring into an
uptime monitor or an orchestrator's readiness probe -- `/health` only
confirms the process is alive, not that it can actually do anything.

## 8. Scaling notes

- **Backend**: `Dockerfile.prod` runs `uvicorn` with `WEB_CONCURRENCY`
  workers (default 4). Bump it via an environment override, or run
  multiple `backend` replicas behind the proxy if you outgrow one host.
- **Celery**: static analysis (pefile/lief parsing, YARA matching) is
  CPU-bound. Scale `celery_worker` horizontally (`docker compose -f
  docker-compose.prod.yml up -d --scale celery_worker=3`) before
  increasing per-worker concurrency.
- **Uploads**: `uploaded_files` is a named Docker volume shared by
  `backend` and `celery_worker` so either can read a file the other
  wrote. For multi-host scaling, replace it with shared/object storage
  (S3, etc.) -- `app/services/file_storage.py` is the one place that
  would need to change.

## 9. Backups

```bash
docker compose -f docker-compose.prod.yml exec db \
  pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" > backup-$(date +%F).sql
```

Automate this (cron + the above, or your cloud provider's managed
Postgres snapshotting if you swap the `db` service for one).

## 10. Before you actually go live

- [ ] `SECRET_KEY` is a real random value, not the placeholder
- [ ] `POSTGRES_PASSWORD` is a real random value, not the placeholder
- [ ] `ENVIRONMENT=production` is set
- [ ] TLS is in front of both `backend` and `frontend` (step 6)
- [ ] `CORS_ORIGINS` lists only your real frontend origin(s)
- [ ] SMTP is configured if you need real password-reset emails
- [ ] `alembic upgrade head` has been run (step 4)
- [ ] You have at least one admin account (step 5)
- [ ] `docker compose -f docker-compose.prod.yml logs -f` shows JSON log
      lines (confirms `ENVIRONMENT=production` took effect in
      `app/core/logging_config.py`)
- [ ] A backup ran successfully at least once (step 9)

## CI/CD

`.github/workflows/ci.yml` runs on every push/PR to `main`: backend
unit tests + a full compile check, and a frontend lint + production
build. It doesn't deploy anywhere on its own -- add a deploy step (SSH +
`docker compose pull && up -d`, or push images to a registry and let
your host pull them) once you have a target server, since that step is
inherently specific to *where* you're deploying.
