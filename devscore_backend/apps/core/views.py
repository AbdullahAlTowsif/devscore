"""Core API views (health and shared utilities)."""

from django.db import connections
from drf_spectacular.utils import extend_schema
from rest_framework.authentication import BaseAuthentication
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle
from rest_framework.views import APIView


class HealthView(APIView):
    """Liveness probe used by local tooling and deployment platforms."""

    authentication_classes: list[type[BaseAuthentication]] = []
    permission_classes: list[type[BasePermission]] = [AllowAny]
    throttle_classes: list[type[BaseThrottle]] = []

    @extend_schema(
        responses={
            200: {
                "type": "object",
                "properties": {
                    "status": {"type": "string"},
                    "database": {"type": "string"},
                    "version": {"type": "string"},
                },
            }
        }
    )
    def get(self, request):
        database = "ok"
        try:
            connections["default"].cursor().close()
        except Exception:  # pragma: no cover - infrastructure failure path
            database = "unavailable"

        return Response(
            {
                "status": "ok",
                "database": database,
                "version": "0.1.0",
            }
        )


class ApiNotFoundView(APIView):
    """Return the standard error envelope for unknown /api/v1 paths."""

    authentication_classes: list[type[BaseAuthentication]] = []
    permission_classes: list[type[BasePermission]] = [AllowAny]
    throttle_classes: list[type[BaseThrottle]] = []

    @extend_schema(exclude=True)
    def get(self, request, path: str = ""):
        return Response(
            {
                "success": False,
                "message": "Not found",
                "errors": [
                    {
                        "field": "non_field_errors",
                        "message": "The requested API endpoint does not exist.",
                    }
                ],
            },
            status=404,
        )
