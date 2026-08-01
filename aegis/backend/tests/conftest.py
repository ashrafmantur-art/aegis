"""
Sets required env vars *before* anything under app/ is imported -- Settings
(app/core/config.py) has no defaults for DATABASE_URL/SECRET_KEY since a
real deployment must always set them explicitly. These tests never touch
a real database (SQLAlchemy engines are lazy: create_engine() doesn't
connect until you actually query), so a syntactically valid but
non-existent connection string is all that's needed to import the
modules under test.

If a real DATABASE_URL/SECRET_KEY is already set in the environment
(e.g. a CI job that also runs integration tests against a real Postgres
service container), those take precedence -- setdefault, not overwrite.
"""

import os

os.environ.setdefault("DATABASE_URL", "postgresql://test:test@localhost:5432/test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production-use-only-in-ci")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
