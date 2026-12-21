"""Core API views (health and shared utilities)."""

from django.db import connections
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.authentication import BaseAuthentication
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle
from rest_framework.views import APIView

from apps.accounts.permissions import IsNotDemo
from apps.core.serializers import (
    UploadSignatureResponseSerializer,
    UploadSignatureSerializer,
)
from apps.core.services import create_upload_signature
from apps.core.throttling import UploadSignatureRateThrottle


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


class UploadSignatureView(APIView):
    """Create an owned upload intent and return signed Cloudinary params."""

    permission_classes = [IsAuthenticated, IsNotDemo]
    throttle_classes = [UploadSignatureRateThrottle]

    @extend_schema(
        request=UploadSignatureSerializer,
        responses={201: UploadSignatureResponseSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = UploadSignatureSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        intent, signed = create_upload_signature(
            user=request.user,
            purpose=data["purpose"],
            filename=data["filename"],
            content_type=data["content_type"],
            size_bytes=data["size_bytes"],
        )
        payload = UploadSignatureResponseSerializer(
            {
                "upload_id": intent.id,
                "upload_url": signed["upload_url"],
                "fields": signed["fields"],
                "expires_at": signed["expires_at"],
            }
        ).data
        response = Response(
            {
                "success": True,
                "message": "Upload signature created.",
                "data": payload,
            },
            status=status.HTTP_201_CREATED,
        )
        response["Cache-Control"] = "no-store"
        return response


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
