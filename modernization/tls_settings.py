"""Settings for an isolated TLS rehearsal behind a trusted reverse proxy."""
from opentreemap.settings import *  # noqa

ALLOWED_HOSTS = ["localhost"]
SECURE_SSL_REDIRECT = True
# Test on disposable localhost only. No public domain is enrolled.
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
X_FRAME_OPTIONS = "DENY"
