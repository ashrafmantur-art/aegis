# AI Based Malware Detection

**AI-Powered Malware Detection & Threat Intelligence Platform**

An AI-powered static malware analysis platform: upload a file, extract static
features (hashes, entropy, PE structure, imports, strings), run it through
rule-based and ML-based detection, and get back a professional analysis
report — file hashes, predicted family, confidence, risk level, and
recommended actions.

## Current status: all 4 phases complete

Ships a working FastAPI backend (JWT auth + role-based admin, PostgreSQL,
Alembic migrations), the full static malware-detection engine (hashing,
entropy, PE/import analysis, YARA, ML classification against 12 malware
families with a Random Forest / XGBoost training pipeline), background
scanning via Celery with hash-based result caching, email notifications,
rate limiting, a complete Next.js dashboard wired end-to-end to the real
API, an admin panel, CI (GitHub Actions), and a production deployment
setup (multi-stage Docker images + [DEPLOYMENT.md](DEPLOYMENT.md)).

## Roadmap

- [x] **Phase 1** — Project scaffold, database, auth backend
- [x] **Phase 2** — Feature extraction (hashes, entropy, PE/imports, YARA) + ML classification + training pipeline
- [x] **Phase 3** — Next.js dashboard (upload flow, results, charts)
- [x] **Phase 4** — Background scanning (Celery), caching, admin panel, rate limiting, email, CI/CD, production Docker + deployment guide

## Tech stack

| Layer | Stack |
|---|---|
| Backend | FastAPI, SQLAlchemy, Alembic, PostgreSQL, Redis, Celery, JWT, slowapi (rate limiting) |
| Detection / ML | pefile, LIEF, python-magic, YARA, scikit-learn, XGBoost |
| Frontend | Next.js (App Router), TypeScript, TailwindCSS, Framer Motion, Three.js, Chart.js |
| Ops | Docker (multi-stage prod images), GitHub Actions CI, pytest |

## Project structure

```
ai-based-malware-detection/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app entrypoint
│   │   ├── core/                 # config, DB session, JWT/security, rate limiting, logging, Celery app
│   │   ├── models/               # SQLAlchemy ORM models
│   │   ├── schemas/               # Pydantic request/response schemas
│   │   ├── api/v1/               # route handlers (auth, scan, admin)
│   │   ├── services/              # file storage, YARA engine, risk engine, scan pipeline, email
│   │   ├── tasks/                 # Celery task(s)
│   │   └── yara_rules/            # *.yar rule files
│   ├── alembic/                  # database migrations
│   ├── ml/                       # feature extraction, training pipeline, serving
│   │   ├── training/              # train.py, test.py
│   │   ├── datasets/               # raw/ + processed/ feature cache + demo dataset generator
│   │   └── models/                 # trained model artifact + metrics reports
│   ├── tests/                    # pytest unit tests (no DB required)
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── Dockerfile                # dev image (used by docker-compose.yml)
│   └── Dockerfile.prod           # production image (used by docker-compose.prod.yml)
├── frontend/                     # Next.js dashboard (App Router, TypeScript, Tailwind)
│   ├── src/app/                   # landing, auth, and dashboard pages (incl. /dashboard/admin)
│   ├── src/components/            # ui, layout, charts, background, scan, auth
│   ├── src/lib/                   # API client, types, auth context, PDF export
│   ├── Dockerfile                # dev image
│   └── Dockerfile.prod           # production image (standalone Next.js output)
├── .github/workflows/ci.yml      # backend tests + frontend build, on every push/PR
├── database.sql                  # reference schema (also used by docker-compose)
├── docker-compose.yml            # local development
├── docker-compose.prod.yml       # production (see DEPLOYMENT.md)
├── DEPLOYMENT.md
└── .env.example
```

## Running it

### Option A — Docker (recommended for local dev)

```bash
cp .env.example .env        # then edit SECRET_KEY and the Postgres password
docker compose up --build
```

API: http://localhost:8000 — interactive docs: http://localhost:8000/docs
App: http://localhost:3000

This also starts a `celery_worker` container for background scanning. If
you'd rather run everything without Docker, the API still works without a
worker running at all -- see "Background scanning" below.

First build takes a few minutes (installing backend + frontend
dependencies from scratch). `backend` and `frontend` both wait on real
healthchecks (`db` via `pg_isready`, `redis` via `redis-cli ping`,
`backend` via its own `/health` endpoint) rather than just "container
started," specifically so `backend` never races Postgres before it's
actually accepting connections -- a real failure mode this project hit
once, not a hypothetical one.

#### Troubleshooting

- **Postgres auth errors after changing `.env`** — almost always a stale
  `postgres_data` volume from an earlier run with different/empty
  credentials baked in (Postgres only runs its init script once, on a
  brand-new empty volume). Fix: `docker compose down -v` to drop it,
  then `docker compose up --build` again.
- **Frontend container crash-loops or won't start** — if you ever ran
  `npm install` directly on your host (outside Docker) before building,
  and you're on Windows or macOS, your host's `node_modules` contains
  platform-specific native binaries (Next.js's SWC compiler) that can't
  run inside the Linux container. `frontend/.dockerignore` prevents this
  from being copied into the image in the first place, and
  `docker-compose.yml`'s anonymous volumes for `node_modules`/`.next`
  prevent the bind mount from overwriting the container's own copy at
  runtime either -- but if you hit this on an older checkout, delete
  your host's `frontend/node_modules` and `frontend/.next`, then rebuild.
- **A container exits immediately with no useful error** — check
  `docker compose logs backend` (or `frontend`/`celery_worker`) rather
  than just the top-level `docker compose up` output, which interleaves
  everything.
- **Ports already in use** — something else on your machine is already
  bound to 3000, 8000, 5432, or 6379. Stop it, or edit the `ports:` lines
  in `docker-compose.yml`.

### Option B — Local, in VS Code

Backend:

```bash
cd backend
python -m venv venv
source venv/bin/activate     # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env      # point DATABASE_URL at a local Postgres instance
alembic upgrade head         # create the schema
uvicorn app.main:app --reload
```

Frontend (separate terminal):

```bash
cd frontend
npm install
cp .env.local.example .env.local   # defaults work as-is against localhost:8000
npm run dev
```

Then open http://localhost:3000, register an account, and upload a file.

### Deploying to a real server

See [DEPLOYMENT.md](DEPLOYMENT.md) — environment variables, migrations,
creating the first admin user, TLS, scaling, and backups.

## Background scanning

Uploads are analyzed by a Celery worker so the upload request returns
immediately (`202 Accepted`) instead of blocking on parsing. If no worker
is running -- e.g. you only ran `uvicorn app.main:app --reload` without
`celery -A app.core.celery_app worker`, or Redis isn't reachable -- the
API automatically falls back to analyzing the file inline, synchronously,
so it still works end-to-end with fewer moving parts for local dev. The
frontend polls `GET /scan/{id}` either way, so this is invisible from the
UI beyond how long the result takes to show up.

Re-uploading a file whose exact content has already been analyzed (same
SHA256) skips analysis entirely and returns the cached result instantly.

## Testing

```bash
cd backend
pip install -r requirements-dev.txt
pytest -v
```

The suite covers feature extraction, risk scoring, label-data
consistency, the scan-caching logic, and auth/security (password
hashing, JWT, password-reset tokens) -- all without needing a running
database. `.github/workflows/ci.yml` runs this plus a frontend
lint+build on every push.

## Try the auth flow

```bash
# Register
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","username":"you","password":"a-strong-password"}'

# Login (form-encoded, per OAuth2 password flow)
curl -X POST http://localhost:8000/api/v1/auth/login \
  -d "username=you@example.com&password=a-strong-password"

# Use the returned access_token
curl http://localhost:8000/api/v1/auth/me \
  -H "Authorization: Bearer <token>"
```

## Admin panel

There's no self-service way to become an admin (by design). Promote the
first one directly in the database, then manage everything else --
users, roles, cross-user scan visibility, system stats -- from
`/dashboard/admin` in the app. See [DEPLOYMENT.md](DEPLOYMENT.md#5-create-the-first-admin-user)
for the exact command.

## A note on the ML model

A demo model already ships in `backend/ml/models/` (trained on the
synthetic dataset from `ml/datasets/generate_demo_dataset.py` — 780
samples, 13 classes) so the classifier works out of the box; if no model
artifact is present the API falls back to a transparent heuristic scorer
instead of failing. **Demo-model accuracy numbers are not meaningful** —
see the warning in `generate_demo_dataset.py` — they only confirm the
pipeline runs end-to-end.

For a real model, point `ml/dataset_loader.py` at an actual labeled
corpus (EMBER for a binary benign/malicious signal, MalwareBazaar for
family-tagged samples, or your own) and re-run:

```bash
cd backend
python -m ml.training.train --rebuild-cache
```

That needs real internet access and several GB of disk for the dataset
itself — not something a chat sandbox can do — which is why the demo
dataset exists as a stand-in.

## What's been verified vs. what hasn't

This was built and reviewed in a sandboxed environment without full
internet access, which shaped what could actually be executed rather
than just read. Two rounds of this now -- the second specifically to
chase down a real `docker compose up --build` failure -- so this section
covers both what runs and what was diagnosed.

**The Docker fix, and why it was a real bug, not a guess.** `app/main.py`
calls `Base.metadata.create_all(bind=engine)` at import time -- before
Uvicorn even starts listening -- so the backend tries to reach Postgres
the instant the container starts. The original `docker-compose.yml` used
`depends_on: db: condition: service_started`, which only waits for the
Postgres *container* to launch, not for Postgres itself to finish
initializing and accept connections (that gap is commonly a couple of
seconds, sometimes more on a slow disk). `backend` could lose that race.
The fix -- real healthchecks (`pg_isready -d <db>`, `redis-cli ping`, an
HTTP probe against `/health`) paired with `depends_on: condition:
service_healthy` -- closes it. Confirmed by reading `create_all()`'s
actual call site, not by assumption. The other half of the fix,
`frontend/.dockerignore`, addresses a separate, equally real failure
mode: without it, a host-built `node_modules` (Windows or macOS) gets
copied over the container's freshly-installed Linux one during `COPY .
.`, and Next.js's native SWC binaries aren't cross-platform -- that alone
crash-loops the frontend container.

- **Actually executed against real code, this round**: wrote an
  AST-based scanner over every backend `.py` file and every frontend
  `.ts`/`.tsx` file and diffed the imports against `requirements.txt`/
  `package.json` -- everything resolves. Loaded the actual shipped
  `ml/models/best_model.joblib` and ran a synthetic file through the real
  `extract_static_features -> vectorize -> predict` pipeline end-to-end;
  it produced a real prediction with no shape mismatches. For
  `app/core/security.py` specifically (JWT + password hashing) --
  python-jose and passlib aren't installable in this sandbox, so instead
  of leaving it at "reviewed," I wrote thin adapter shims (real PyJWT
  underneath for the JWT half, real salted PBKDF2-SHA256 underneath for
  the hashing half -- genuine crypto primitives standing in for the
  specific libraries, not reimplementations of security.py's own logic)
  and ran every assertion in `test_security.py` against the actual,
  unmodified `security.py`. All pass, including the password-reset
  self-invalidation logic.
- **Actually run and passing, from before**: the ML training pipeline
  end-to-end (`ml/training/train.py` against the demo dataset), and
  `test_labels.py`, `test_feature_extractor.py`, and `test_risk_engine.py`
  against the real modules.
- **Logic manually verified, but not through the real import path**:
  `test_scan_pipeline_caching.py` needs SQLAlchemy to even import, which
  wasn't installable here -- verified instead by hand-copying
  `clone_cached_analysis`'s exact body into a standalone script and
  confirming every assertion holds against that faithful copy.
- **Reviewed very carefully, still not executed**: the frontend build
  itself (`npm install`/`next build`) and YARA rule compilation (no
  yara-python here). For the frontend, every `@/` import was checked
  against real exports, every lucide-react icon name checked against
  the pinned `^0.395.0` version specifically via web search (npm's
  caret range for a `0.x` package locks the minor version, so this
  matters), and Tailwind/PostCSS/TS config files checked for consistency.
  For YARA, the five `.yar` files were read for syntax correctness by
  eye; `yara_engine.py`'s compile step is wrapped so a bad rule disables
  matching gracefully rather than crashing the app either way.

Two real bugs were caught this way across both rounds, both by actually
running code, not by reading it: a regex in `feature_extractor.py` was
silently truncating every extracted URL down to just its scheme
(`"http"`) due to an unnecessary capturing group -- found by running the
function against sample bytes -- and the hash-cache-hit path in
`scan.py` originally skipped the high/critical-risk email notification
that the normal analysis path sends. Both are fixed, the first with a
regression test. Worth keeping in mind that bugs of that flavor --
correct-looking code that misbehaves at runtime, or two code paths that
quietly drift apart -- are the ones most likely to still be hiding in
whatever couldn't be executed here: primarily the frontend build itself.
If `npm run build` or `pytest` turn up anything, that's genuinely useful
signal, not a sign something was done carelessly -- it's the one gap
this process couldn't close from inside a sandbox with no npm registry
access.

## License

Built for academic / portfolio use.
