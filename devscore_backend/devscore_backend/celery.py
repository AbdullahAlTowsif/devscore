"""Celery application for DevScore."""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "devscore_backend.settings.development")

app = Celery("devscore")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@app.task(bind=True)
def debug_task(self) -> None:
    """Simple task used to verify a worker is configured correctly."""
    print(f"Request: {self.request!r}")
