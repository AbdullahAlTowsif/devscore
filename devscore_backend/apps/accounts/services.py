"""Authentication business logic."""

from typing import cast

from django.contrib.auth import authenticate, get_user_model
from django.db import transaction
from rest_framework.exceptions import AuthenticationFailed, NotFound, PermissionDenied
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .selectors import get_demo_user, get_user_by_email
from .serializers import AuthTokenSerializer

User = get_user_model()


def issue_tokens_for_user(user) -> dict[str, str]:
    """Create an access/refresh pair carrying role and email claims."""
    refresh = cast(RefreshToken, AuthTokenSerializer.get_token(user))
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def register_user(*, email: str, password: str, role: str, first_name: str = "",
                  last_name: str = "") -> tuple:
    """Create a candidate or recruiter account and issue tokens."""
    with transaction.atomic():
        user = User.objects.create_user(
            email=email.strip().lower(),
            password=password,
            first_name=first_name,
            last_name=last_name,
            role=role,
            is_verified=False,
            is_demo=False,
        )
    tokens = issue_tokens_for_user(user)
    return user, tokens


def authenticate_user(*, email: str, password: str):
    """Validate credentials and block inactive/suspended accounts."""
    normalized_email = email.strip().lower()
    existing = get_user_by_email(normalized_email)
    if existing is not None and not existing.is_active:
        # Still run the password check so disabled accounts do not leak timing.
        existing.check_password(password)
        raise AuthenticationFailed("This account is disabled.")

    user = authenticate(username=normalized_email, password=password)
    if user is None:
        raise AuthenticationFailed("Invalid email or password.")
    if not user.is_active:
        raise AuthenticationFailed("This account is disabled.")
    return user


def refresh_tokens(*, refresh: str) -> dict[str, str]:
    """Rotate a refresh token (blacklisting the old one) and return new tokens."""
    try:
        old_token = RefreshToken(refresh)  # type: ignore[arg-type]
    except TokenError:
        raise AuthenticationFailed("Invalid or expired refresh token.")

    user_id = old_token.get("user_id")
    user = User.objects.filter(pk=user_id).first()
    if user is None or not user.is_active:
        raise AuthenticationFailed("This account is disabled.")

    serializer = TokenRefreshSerializer(data={"refresh": refresh})
    try:
        serializer.is_valid(raise_exception=True)
    except InvalidToken:
        raise AuthenticationFailed("Invalid or expired refresh token.")

    data = serializer.validated_data
    return {
        "access": str(data["access"]),
        "refresh": str(data.get("refresh", refresh)),
    }


def logout_user(*, refresh: str) -> None:
    """Blacklist the supplied refresh token. Invalid tokens are rejected."""
    try:
        token = RefreshToken(refresh)  # type: ignore[arg-type]
        token.blacklist()
    except (TokenError, AttributeError):
        raise NotFound("Refresh token is invalid or already blacklisted.")


def demo_login(*, role: str) -> tuple:
    """Log into the seeded demo account for the requested role."""
    user = get_demo_user(role)
    if user is None:
        raise NotFound("Demo account is not configured for this role.")
    tokens = issue_tokens_for_user(user)
    return user, tokens


def ensure_not_demo(user, action: str = "perform this action") -> None:
    """Demo accounts are shared and cannot perform privileged mutations."""
    if getattr(user, "is_demo", False):
        raise PermissionDenied(f"Demo accounts cannot {action}.")
