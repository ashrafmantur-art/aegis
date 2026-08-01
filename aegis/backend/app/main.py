import logging
import time
import uuid

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import Base, engine
from app.core.logging_config import configure_logging
from app.core.rate_limit import limiter
from app.models import Report, ScanResult, User  # noqa: F401  (registers models with Base)

configure_logging()
logger = logging.getLogger("aegis.main")

# Dev convenience: auto-create tables on startup if they don't exist yet.
# Production should rely on `alembic upgrade head` (see backend/alembic/)
# instead -- create_all() never alters existing tables, so once a real
# migration history exists, this line becomes a harmless no-op there.
#
# NOTE ON STALE SCHEMAS: create_all() only creates tables that don't exist
# yet -- it will NOT add new columns to a table that's already there. If
# you've iterated on the models across many `docker compose up` sessions,
# your local Postgres volume can end up with an *older* shape than the
# current code expects, and every insert/select against the drifted table
# fails identically regardless of what file you upload. If /health/ready
# below reports checks.schema as an error, that's what's happening --
# run `docker compose down -v` once to drop the volume and let it be
# recreated from scratch (see database.sql / alembic/versions/0001_*.py).
if settings.ENVIRONMENT != "production":
    Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="0.1.0",
    description="AI-powered static malware detection platform.",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    """
    Assigns every request a short correlation id (echoed back as
    X-Request-ID), and logs a start/end line with method, path, status,
    and duration. This is what makes "check the logs" an actionable
    instruction instead of a shrug -- when the frontend shows an error,
    the request id printed in the browser console / response header can
    be grepped directly out of `docker compose logs backend`.
    """
    request_id = uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    start = time.perf_counter()

    logger.info("--> %s %s [%s]", request.method, request.url.path, request_id)
    try:
        response = await call_next(request)
    except Exception:
        # Belt-and-suspenders: the handlers below should catch everything
        # that reaches the router, but a failure in *middleware itself*
        # (rare, but e.g. a broken third-party ASGI middleware) would
        # otherwise skip our logging entirely. Log it here too, then
        # re-raise so Starlette's stack still produces a response.
        duration_ms = (time.perf_counter() - start) * 1000
        logger.exception(
            "<-- %s %s [%s] UNHANDLED after %.1fms",
            request.method, request.url.path, request_id, duration_ms,
        )
        raise

    duration_ms = (time.perf_counter() - start) * 1000
    response.headers["X-Request-ID"] = request_id
    log_level = logging.WARNING if response.status_code >= 500 else logging.INFO
    logger.log(
        log_level,
        "<-- %s %s [%s] %s %.1fms",
        request.method, request.url.path, request_id, response.status_code, duration_ms,
    )
    return response


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "unknown")


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """
    Re-implements FastAPI's default HTTPException handling (which we'd
    otherwise get for free) so every deliberate `raise HTTPException(...)`
    -- 400s, 401s, 404s, the 413 in file_storage.py, etc. -- also gets a
    request id on it, consistent with the catch-all handler below. Body
    shape (`{"detail": ...}`) is unchanged, so nothing on the frontend
    (extractErrorMessage) needs to know this exists.
    """
    if exc.status_code >= 500:
        logger.error("HTTPException %s on %s [%s]: %s", exc.status_code, request.url.path, _request_id(request), exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "request_id": _request_id(request)},
        headers=getattr(exc, "headers", None),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Same 422 shape FastAPI already returns, plus a request id and a server-side log line."""
    logger.info(
        "Validation error on %s %s [%s]: %s",
        request.method, request.url.path, _request_id(request), exc.errors(),
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.errors(), "request_id": _request_id(request)},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Catch-all for anything that isn't a deliberate HTTPException --
    unexpected DB errors, a stale-schema column mismatch, a library
    raising something we didn't anticipate, etc. Without this, Starlette's
    default behavior is a bare "Internal Server Error" with no body the
    frontend can parse as JSON, which is exactly the unhelpful, opaque
    500 this project's brief asked to get rid of.
    Always logged with a full traceback + request id server-side. The
    response body includes the real exception in non-production so local
    `docker compose up` debugging is immediate; production only ever gets
    a generic message plus the request id to correlate with server logs.
    """
    request_id = _request_id(request)
    logger.exception(
        "Unhandled %s on %s %s [%s]",
        type(exc).__name__, request.method, request.url.path, request_id,
    )

    if settings.ENVIRONMENT == "production":
        detail = "An unexpected error occurred. Please try again or contact support with this request ID."
    else:
        detail = f"{type(exc).__name__}: {exc}"

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": detail, "request_id": request_id},
    )


app.include_router(api_router, prefix="/api/v1")


@app.get("/", tags=["Health"])
def root():
    return {"service": settings.PROJECT_NAME, "status": "online"}


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy"}


@app.get("/health/ready", tags=["Health"])
def readiness_check():
    """
    Deeper check than /health -- actually exercises the database, Redis,
    and ML model artifact instead of just confirming the process is
    alive. Meant for orchestrator readiness probes / uptime monitoring,
    not for every request, so nothing here is cached or optimized for
    high call volume.
    """
    from sqlalchemy import text

    from app.core.database import engine
    from ml.model_loader import is_model_available

    checks: dict[str, str] = {}

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error: {exc}"

    try:
        # Every column app/services/scan_pipeline.py writes to on a
        # completed scan, in one query. This is the single most common way
        # this project breaks in local dev: a Postgres volume created by an
        # older version of app/models/scan.py (create_all() never alters
        # existing tables -- see the comment above this file's imports).
        # If this fails, the error below is the exact missing/renamed
        # column, not a guess -- fix the schema (`docker compose down -v`
        # for a clean dev volume, or `alembic upgrade head`) rather than
        # the application code.
        with engine.connect() as conn:
            conn.execute(
                text(
                    "SELECT id, user_id, file_name, file_type, file_size_bytes, "
                    "stored_path, md5, sha1, sha256, entropy, predicted_family, "
                    "confidence_score, risk_level, yara_matches, suspicious_apis, "
                    "static_analysis, status, created_at, completed_at "
                    "FROM scan_results LIMIT 0"
                )
            )
        checks["schema"] = "ok"
    except Exception as exc:
        checks["schema"] = f"error: {exc}"

    try:
        import redis as redis_client

        redis_client.from_url(settings.REDIS_URL, socket_connect_timeout=2).ping()
        checks["redis"] = "ok"
    except Exception as exc:
        checks["redis"] = f"error: {exc}"

    checks["ml_model"] = "trained_model_loaded" if is_model_available() else "heuristic_fallback_active"

    healthy = all(v == "ok" or v in ("trained_model_loaded", "heuristic_fallback_active") for v in checks.values())
    return {
        "status": "ready" if healthy else "degraded",
        "checks": checks,
        "hint": None
        if healthy
        else (
            "One or more dependencies are degraded -- see `checks` above for the exact error. "
            "A `checks.schema` error almost always means a stale Postgres volume from an earlier "
            "version of the models; run `docker compose down -v` to reset it. A `checks.redis` "
            "error means Celery/rate-limiting can't reach Redis (uploads still work via the "
            "synchronous fallback, just slower)."
        ),
    }
