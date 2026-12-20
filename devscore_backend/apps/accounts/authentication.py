"""JWT authentication that also requires a verified email address."""

from typing import Any

from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication


class VerifiedJWTAuthentication(JWTAuthentication):
    """Reject tokens belonging to inactive or unverified accounts."""

    def get_user(self, validated_token: Any):
        user = super().get_user(validated_token)
        if not getattr(user, "is_verified", False):
            raise AuthenticationFailed(
                "Please verify your email address before continuing.",
                code="email_not_verified",
            )
        return user


class VerifiedJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    """Document the verified JWT bearer scheme in the OpenAPI schema."""

    target_class = "apps.accounts.authentication.VerifiedJWTAuthentication"
    name = "verifiedJwtAuth"

    def get_security_definition(self, auto_schema: Any) -> dict[str, str]:
        return {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
        }
