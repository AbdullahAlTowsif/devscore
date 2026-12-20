"""Celery tasks shared across apps."""

from typing import Any

from celery import shared_task

from apps.core.emails import send_transactional_email


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_transactional_email_task(
    self,
    *,
    to_email: str,
    subject: str,
    template_name: str,
    context: dict[str, Any],
) -> None:
    """Deliver a transactional email with bounded retries."""
    try:
        send_transactional_email(
            to_email=to_email,
            subject=subject,
            template_name=template_name,
            context=context,
        )
    except Exception as exc:
        raise self.retry(exc=exc)
