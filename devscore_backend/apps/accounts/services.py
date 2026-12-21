"""Authentication business logic."""

from typing import cast

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    NotFound,
    PermissionDenied,
    ValidationError,
)
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.emails import schedule_transactional_email

from .google import GoogleAuthInvalid, GoogleAuthNotConfigured, verify_google_id_token
from .models import AccountActionToken, CandidateProfile, User, normalize_email_address
from .selectors import get_demo_user, get_user_by_email
from .serializers import AuthTokenSerializer
from .tokens import (
    InvalidActionToken,
    consume_action_token,
    issue_action_token,
    lock_action_token,
    mark_token_consumed,
)

ALLOWED_SOCIAL_ROLES = (User.Role.CANDIDATE, User.Role.RECRUITER)


class EmailNotVerified(APIException):
    status_code = 403
    default_detail = (
        "Please verify your email address before logging in. "
        "You can request a new verification email."
    )
    default_code = "email_not_verified"


class GoogleLoginNotConfigured(APIException):
    status_code = 503
    default_detail = "Google login is not configured on this server."
    default_code = "google_not_configured"


class Conflict(APIException):
    status_code = 409
    default_detail = "Conflict"
    default_code = "conflict"


def issue_tokens_for_user(user) -> dict[str, str]:
    """Create an access/refresh pair carrying role and email claims."""
    refresh = cast(RefreshToken, AuthTokenSerializer.get_token(user))
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def blacklist_user_refresh_tokens(user) -> None:
    """Blacklist every outstanding refresh token issued to the user."""
    now = timezone.now()
    outstanding = list(
        OutstandingToken.objects.filter(user=user, expires_at__gt=now)
    )
    if not outstanding:
        return
    already_blacklisted = set(
        BlacklistedToken.objects.filter(token__in=outstanding).values_list(
            "token_id", flat=True
        )
    )
    BlacklistedToken.objects.bulk_create(
        [
            BlacklistedToken(token=token)
            for token in outstanding
            if token.id not in already_blacklisted
        ],
        ignore_conflicts=True,
    )


def send_verification_email(user: User, raw_token: str) -> None:
    verification_url = f"{settings.FRONTEND_URL}/verify-email?token={raw_token}"
    ttl_hours = max(1, int(settings.EMAIL_VERIFICATION_TTL.total_seconds() // 3600))
    schedule_transactional_email(
        to_email=user.email,
        subject="Verify your DevScore email address",
        template_name="account/verify_email",
        context={
            "email": user.email,
            "first_name": user.first_name,
            "verification_url": verification_url,
            "ttl_hours": ttl_hours,
        },
    )


def send_password_reset_email(user: User, raw_token: str) -> None:
    reset_url = f"{settings.FRONTEND_URL}/reset-password?token={raw_token}"
    ttl_minutes = max(1, int(settings.PASSWORD_RESET_TTL.total_seconds() // 60))
    schedule_transactional_email(
        to_email=user.email,
        subject="Reset your DevScore password",
        template_name="account/password_reset",
        context={
            "email": user.email,
            "first_name": user.first_name,
            "reset_url": reset_url,
            "ttl_minutes": ttl_minutes,
        },
    )


def create_profile_for_new_user(user: User) -> None:
    """Create the matching role profile inside the caller's transaction."""
    if user.role == User.Role.CANDIDATE:
        CandidateProfile.objects.create(user=user)
    elif user.role == User.Role.RECRUITER:
        from apps.companies.models import Company

        Company.objects.create(owner=user)


def register_user(
    *,
    email: str,
    password: str,
    role: str,
    first_name: str = "",
    last_name: str = "",
) -> User:
    """Create an unverified account and send its verification email."""
    with transaction.atomic():
        user = User.objects.create_user(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            role=role,
            is_verified=False,
            is_demo=False,
        )
        create_profile_for_new_user(user)
        raw_token = issue_action_token(
            user,
            AccountActionToken.Purpose.EMAIL_VERIFICATION,
            settings.EMAIL_VERIFICATION_TTL,
        )
        send_verification_email(user, raw_token)
    return user


def authenticate_user(*, email: str, password: str):
    """Validate credentials and block inactive, unverified or suspended accounts."""
    normalized_email = normalize_email_address(email)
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
    if not user.is_verified:
        raise EmailNotVerified()
    return user


def verify_email_token(*, token: str) -> User:
    """Consume a verification token and mark the account as verified."""
    user = consume_action_token(token, AccountActionToken.Purpose.EMAIL_VERIFICATION)
    if not user.is_active:
        raise InvalidActionToken()
    if not user.is_verified:
        user.is_verified = True
        user.save(update_fields=["is_verified"])
    return user


def resend_verification_email(*, email: str) -> None:
    """Send a fresh verification email for eligible accounts (silent otherwise)."""
    user = get_user_by_email(normalize_email_address(email))
    if user is None or user.is_demo or not user.is_active or user.is_verified:
        return
    with transaction.atomic():
        raw_token = issue_action_token(
            user,
            AccountActionToken.Purpose.EMAIL_VERIFICATION,
            settings.EMAIL_VERIFICATION_TTL,
        )
        send_verification_email(user, raw_token)


def request_password_reset(*, email: str) -> None:
    """Send a reset link for active non-demo accounts (silent otherwise)."""
    user = get_user_by_email(normalize_email_address(email))
    if user is None or user.is_demo or not user.is_active:
        return
    with transaction.atomic():
        raw_token = issue_action_token(
            user,
            AccountActionToken.Purpose.PASSWORD_RESET,
            settings.PASSWORD_RESET_TTL,
        )
        send_password_reset_email(user, raw_token)


def validate_password_for_user(user: User, password: str, field: str) -> None:
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise ValidationError({field: list(exc.messages)})


def reset_password(*, token: str, password: str) -> User:
    """Consume a reset token, set a new password and revoke active sessions."""
    with transaction.atomic():
        action = lock_action_token(token, AccountActionToken.Purpose.PASSWORD_RESET)
        user = action.user
        if not user.is_active:
            raise InvalidActionToken()
        validate_password_for_user(user, password, "password")
        if user.has_usable_password() and user.check_password(password):
            raise ValidationError(
                {"password": ["Choose a password different from your current password."]}
            )
        mark_token_consumed(action)
        user.set_password(password)
        user.is_verified = True
        user.save(update_fields=["password", "is_verified"])
        blacklist_user_refresh_tokens(user)
    return user


def change_password(
    user: User,
    *,
    current_password: str,
    new_password: str,
) -> tuple[User, dict[str, str]]:
    """Change a password, revoke old sessions and issue a fresh token pair."""
    ensure_not_demo(user, "change their password")
    if not user.has_usable_password() or not user.check_password(current_password):
        raise ValidationError({"current_password": ["Current password is incorrect."]})
    validate_password_for_user(user, new_password, "new_password")
    if user.check_password(new_password):
        raise ValidationError(
            {
                "new_password": [
                    "Choose a password different from your current password."
                ]
            }
        )

    with transaction.atomic():
        user.set_password(new_password)
        user.save(update_fields=["password"])
        blacklist_user_refresh_tokens(user)
        tokens = issue_tokens_for_user(user)
    return user, tokens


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
    if not user.is_verified:
        raise AuthenticationFailed("Please verify your email address before continuing.")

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


def logout_user(*, user, refresh: str) -> None:
    """Blacklist the supplied refresh token if it belongs to the caller."""
    try:
        token = RefreshToken(refresh)  # type: ignore[arg-type]
    except TokenError:
        raise NotFound("Refresh token is invalid or already blacklisted.")
    if str(token.get("user_id")) != str(user.pk):
        raise PermissionDenied("Refresh token does not belong to this account.")
    try:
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


def _resolve_google_user(
    claims: dict,
    role: str | None,
) -> tuple[User, dict[str, str]]:
    google_sub = str(claims["sub"])
    email = normalize_email_address(str(claims["email"]))

    user = User.objects.select_for_update().filter(google_id=google_sub).first()
    if user is not None:
        if user.is_demo:
            raise PermissionDenied("Demo accounts cannot sign in with Google.")
        if not user.is_active:
            raise PermissionDenied("This account is disabled.")
        if not user.is_verified:
            user.is_verified = True
            user.save(update_fields=["is_verified"])
        return user, issue_tokens_for_user(user)

    user = User.objects.select_for_update().filter(email__iexact=email).first()
    if user is not None:
        if user.is_demo:
            raise PermissionDenied("Demo accounts cannot sign in with Google.")
        if not user.is_active:
            raise PermissionDenied("This account is disabled.")
        if user.google_id and user.google_id != google_sub:
            raise Conflict(
                "This email is already linked to a different Google account."
            )
        update_fields: list[str] = []
        if not user.google_id:
            user.google_id = google_sub
            update_fields.append("google_id")
        if not user.is_verified:
            user.is_verified = True
            update_fields.append("is_verified")
        if update_fields:
            user.save(update_fields=update_fields)
        return user, issue_tokens_for_user(user)

    if role not in ALLOWED_SOCIAL_ROLES:
        raise ValidationError(
            {"role": ["Choose whether you are a candidate or a recruiter."]}
        )
    user = User.objects.create_user(
        email=email,
        password=None,
        role=role,
        first_name=str(claims.get("given_name", ""))[:150],
        last_name=str(claims.get("family_name", ""))[:150],
        google_id=google_sub,
        is_verified=True,
        is_demo=False,
    )
    create_profile_for_new_user(user)
    return user, issue_tokens_for_user(user)


def google_login(
    *,
    id_token: str,
    role: str | None = None,
) -> tuple[User, dict[str, str]]:
    """Verify a Google ID token and resolve, link or create the account."""
    try:
        claims = verify_google_id_token(id_token)
    except GoogleAuthNotConfigured:
        raise GoogleLoginNotConfigured()
    except GoogleAuthInvalid:
        raise AuthenticationFailed("Invalid or expired Google credential.")

    try:
        with transaction.atomic():
            return _resolve_google_user(claims, role)
    except IntegrityError:
        try:
            with transaction.atomic():
                return _resolve_google_user(claims, role)
        except IntegrityError:
            raise Conflict("Google account could not be linked. Please try again.")
