"""Small transactional email layer used by feature apps."""

from typing import Any

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string


def send_transactional_email(
    *,
    to_email: str,
    subject: str,
    template_name: str,
    context: dict[str, Any],
) -> None:
    """Render HTML/text templates and deliver through the configured backend."""
    text_body = render_to_string(f"emails/{template_name}.txt", context)
    html_body = render_to_string(f"emails/{template_name}.html", context)
    message = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[to_email],
    )
    message.attach_alternative(html_body, "text/html")
    message.send()


def schedule_transactional_email(
    *,
    to_email: str,
    subject: str,
    template_name: str,
    context: dict[str, Any],
) -> None:
    """Queue delivery after the surrounding database transaction commits."""
    from apps.core.tasks import send_transactional_email_task

    transaction.on_commit(
        lambda: send_transactional_email_task.delay(
            to_email=to_email,
            subject=subject,
            template_name=template_name,
            context=context,
        )
    )
