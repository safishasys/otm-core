"""Opt-in SMTP settings for web and worker containers."""
import json
from pathlib import Path

from opentreemap.settings import *  # noqa

_smtp = json.loads(Path("/run/secrets/smtp.json").read_text())
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = _smtp["host"]
EMAIL_PORT = _smtp["port"]
if EMAIL_PORT not in (465, 587):
    raise ValueError("Unsupported SMTP port")
EMAIL_USE_SSL = EMAIL_PORT == 465
EMAIL_USE_TLS = EMAIL_PORT == 587
EMAIL_HOST_USER = _smtp["username"]
EMAIL_HOST_PASSWORD = _smtp["password"]
EMAIL_TIMEOUT = 20
DEFAULT_FROM_EMAIL = SERVER_EMAIL = SUPPORT_EMAIL_ADDRESS = _smtp["sender"]
del _smtp
