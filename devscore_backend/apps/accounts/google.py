"""Thin adapter around Google's ID-token verification boundary."""

from typing import Any

from django.conf import settings
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token


class GoogleAuthNotConfigured(Exception):
    """Raised when GOOGLE_CLIENT_ID is missing."""


class GoogleAuthInvalid(Exception):
    """Raised when a Google credential cannot be trusted."""


def verify_google_id_token(raw_token: str) -> dict[str, Any]:
    """Verify a Google ID token against the configured client ID.

    Signature, issuer, expiry and audience are checked by google-auth; the
    payload must also carry a subject, email and a verified email flag.
    """
    client_id = getattr(settings, "GOOGLE_CLIENT_ID", "")
    if not client_id:
        raise GoogleAuthNotConfigured()

    try:
        payload = id_token.verify_oauth2_token(
            raw_token,
            google_requests.Request(),
            audience=client_id,
        )
    except Exception as exc:  # google-auth raises several ValueError subclasses
        raise GoogleAuthInvalid() from exc

    if (
        not payload.get("sub")
        or not payload.get("email")
        or payload.get("email_verified") is not True
    ):
        raise GoogleAuthInvalid()
    return dict(payload)
