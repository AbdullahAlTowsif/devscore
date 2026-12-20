"""Hashed, expiring, single-use account action tokens."""

import hashlib
import secrets
from datetime import datetime, timedelta

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import AccountActionToken, User

TOKEN_BYTES = 32
INVALID_TOKEN_MESSAGE = "This link is invalid or has expired."


def hash_token(raw_token: str) -> str:
    """Return the SHA-256 digest stored for a raw token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_raw_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def invalidate_action_tokens(
    user: User,
    purpose: str,
    now: datetime | None = None,
) -> None:
    """Mark every unused token for the user/purpose as consumed."""
    timestamp = now or timezone.now()
    AccountActionToken.objects.filter(
        user=user,
        purpose=purpose,
        used_at__isnull=True,
    ).update(used_at=timestamp)


def issue_action_token(user: User, purpose: str, ttl: timedelta) -> str:
    """Create a fresh token, invalidating any earlier unused ones.

    The raw token is returned once for email delivery; only its digest is stored.
    """
    raw_token = generate_raw_token()
    now = timezone.now()
    invalidate_action_tokens(user, purpose, now)
    AccountActionToken.objects.create(
        user=user,
        purpose=purpose,
        token_hash=hash_token(raw_token),
        expires_at=now + ttl,
    )
    return raw_token


class InvalidActionToken(ValidationError):
    """Uniform error for unknown, expired or already-used tokens."""

    def __init__(self) -> None:
        super().__init__({"token": [INVALID_TOKEN_MESSAGE]})


def lock_action_token(raw_token: str, purpose: str) -> AccountActionToken:
    """Fetch and lock a valid unused token inside the caller's transaction."""
    now = timezone.now()
    digest = hash_token(raw_token)
    token = (
        AccountActionToken.objects.select_for_update()
        .select_related("user")
        .filter(token_hash=digest, purpose=purpose)
        .first()
    )
    if token is None or token.used_at is not None or token.expires_at <= now:
        raise InvalidActionToken()
    return token


def mark_token_consumed(token: AccountActionToken) -> None:
    """Consume a locked token and invalidate siblings for the same user/purpose."""
    now = timezone.now()
    updated = AccountActionToken.objects.filter(
        pk=token.pk,
        used_at__isnull=True,
    ).update(used_at=now)
    if updated != 1:
        raise InvalidActionToken()
    AccountActionToken.objects.filter(
        user=token.user,
        purpose=token.purpose,
        used_at__isnull=True,
    ).update(used_at=now)


def consume_action_token(raw_token: str, purpose: str) -> User:
    """Validate and consume a token atomically, returning its owner."""
    from django.db import transaction

    with transaction.atomic():
        token = lock_action_token(raw_token, purpose)
        user = token.user
        mark_token_consumed(token)
    return user
