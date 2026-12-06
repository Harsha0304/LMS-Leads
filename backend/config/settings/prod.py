import os
from .base import *  # noqa: F403,F401

DEBUG = False

if os.environ.get("SECRET_KEY", "").startswith("dev-insecure"):
    raise RuntimeError("SECRET_KEY must be set to a secure value in production.")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
