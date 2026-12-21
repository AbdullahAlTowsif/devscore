"""Scoped throttles reused by feature apps."""

from django.conf import settings
from rest_framework.request import Request
from rest_framework.throttling import AnonRateThrottle, SimpleRateThrottle, UserRateThrottle


def get_client_ip(request: Request) -> str:
    """Resolve the caller IP, trusting forwarded headers only for the BFF.

    The Next.js BFF forwards the real client IP in ``X-Forwarded-For`` and
    authenticates itself with ``X-BFF-Secret``. Direct clients cannot spoof
    their IP unless they know the shared secret.
    """
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    secret = request.META.get("HTTP_X_BFF_SECRET", "")
    if (
        forwarded_for
        and settings.BFF_SHARED_SECRET
        and secret
        and secret == settings.BFF_SHARED_SECRET
    ):
        return forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


class LoginRateThrottle(SimpleRateThrottle):
    """Rate limit login attempts per email and IP (5/min by default)."""

    scope = "login"

    def get_cache_key(self, request: Request, view) -> str | None:
        email = ""
        try:
            data = request.data
            if hasattr(data, "get"):
                email = str(data.get("email", "")).strip().lower()
        except Exception:
            email = ""
        ident = f"{email or 'anonymous'}:{get_client_ip(request)}"
        return self.cache_format % {"scope": self.scope, "ident": ident}


class RegisterRateThrottle(AnonRateThrottle):
    scope = "register"


class RefreshRateThrottle(SimpleRateThrottle):
    scope = "refresh"

    def get_cache_key(self, request: Request, view) -> str | None:
        return self.cache_format % {
            "scope": self.scope,
            "ident": get_client_ip(request),
        }


class DemoLoginRateThrottle(SimpleRateThrottle):
    scope = "demo_login"

    def get_cache_key(self, request: Request, view) -> str | None:
        return self.cache_format % {
            "scope": self.scope,
            "ident": get_client_ip(request),
        }


class EmailRateThrottle(SimpleRateThrottle):
    """Throttle keyed by submitted email plus client IP."""

    def get_cache_key(self, request: Request, view) -> str | None:
        email = ""
        try:
            data = request.data
            if hasattr(data, "get"):
                email = str(data.get("email", "")).strip().lower()
        except Exception:
            email = ""
        ident = f"{email or 'anonymous'}:{get_client_ip(request)}"
        return self.cache_format % {"scope": self.scope, "ident": ident}


class ForgotPasswordRateThrottle(EmailRateThrottle):
    scope = "forgot_password"


class ResendVerificationRateThrottle(EmailRateThrottle):
    scope = "resend_verification"


class IPOnlyRateThrottle(SimpleRateThrottle):
    """Throttle keyed only by the resolved client IP."""

    def get_cache_key(self, request: Request, view) -> str | None:
        return self.cache_format % {
            "scope": self.scope,
            "ident": get_client_ip(request),
        }


class PasswordResetRateThrottle(IPOnlyRateThrottle):
    scope = "password_reset"


class VerifyEmailRateThrottle(IPOnlyRateThrottle):
    scope = "verify_email"


class GoogleLoginRateThrottle(IPOnlyRateThrottle):
    scope = "google_login"


class ChangePasswordRateThrottle(SimpleRateThrottle):
    scope = "change_password"

    def get_cache_key(self, request: Request, view) -> str | None:
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            ident = f"user:{user.pk}"
        else:
            ident = f"ip:{get_client_ip(request)}"
        return self.cache_format % {"scope": self.scope, "ident": ident}


class ContactRateThrottle(AnonRateThrottle):
    scope = "contact"


class CodeRunRateThrottle(UserRateThrottle):
    scope = "code_run"


class CodeSubmitRateThrottle(UserRateThrottle):
    scope = "code_submit"


class InvitationRateThrottle(UserRateThrottle):
    scope = "invitations"


class UploadSignatureRateThrottle(UserRateThrottle):
    scope = "uploads"
