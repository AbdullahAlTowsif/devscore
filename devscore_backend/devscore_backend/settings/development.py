"""Local development settings."""

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import env

DEBUG = True
ALLOWED_HOSTS = ["*"]

EMAIL_BACKEND = env(
    "EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend"
)
if EMAIL_BACKEND == "anymail.backends.resend.EmailBackend" and not env(
    "RESEND_API_KEY", default=""
):
    raise ImproperlyConfigured(
        "RESEND_API_KEY is required when EMAIL_BACKEND uses the Resend backend."
    )
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

CORS_ALLOW_ALL_ORIGINS = True
