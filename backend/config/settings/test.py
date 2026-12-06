import os
from .base import *  # noqa: F403,F401

DEBUG = False
SECRET_KEY = "test-secret-key-for-automated-test-suite-only"

# Allow running tests against PostgreSQL when POSTGRES_HOST is explicitly configured,
# otherwise fall back to fast isolated SQLite in-memory/file DB when local Postgres isn't running.
if not os.getenv("USE_POSTGRES_FOR_TESTS", "").lower() in ("1", "true", "yes"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": ":memory:",
        }
    }

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Disable throttling in general tests unless explicitly tested
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_CLASSES": (),
}
