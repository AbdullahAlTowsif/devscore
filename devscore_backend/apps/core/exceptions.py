"""DRF exception handling that always returns the standard error envelope."""

import logging
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied, Throttled
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


class Conflict(APIException):
    """HTTP 409 for invalid state transitions or locked resources."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "Conflict"
    default_code = "conflict"


STATUS_MESSAGES = {
    status.HTTP_400_BAD_REQUEST: "Validation failed",
    status.HTTP_401_UNAUTHORIZED: "Authentication required",
    status.HTTP_403_FORBIDDEN: "You do not have permission to perform this action",
    status.HTTP_404_NOT_FOUND: "Not found",
    status.HTTP_405_METHOD_NOT_ALLOWED: "Method not allowed",
    status.HTTP_409_CONFLICT: "Conflict",
    status.HTTP_429_TOO_MANY_REQUESTS: "Too many requests",
    status.HTTP_500_INTERNAL_SERVER_ERROR: "Something went wrong",
}


def _flatten_errors(value: Any, field: str = "non_field_errors") -> list[dict[str, str]]:
    if isinstance(value, dict):
        errors: list[dict[str, str]] = []
        for key, nested in value.items():
            errors.extend(_flatten_errors(nested, str(key)))
        return errors
    if isinstance(value, (list, tuple)):
        errors = []
        for item in value:
            errors.extend(_flatten_errors(item, field))
        return errors
    return [{"field": field, "message": str(value)}]


def _message_from_data(data: Any) -> str | None:
    if isinstance(data, dict) and "detail" in data:
        return str(data["detail"])
    if isinstance(data, list) and data:
        return str(data[0])
    return None


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Normalize every handled exception into ``{success, message, errors}``."""
    if isinstance(exc, DjangoValidationError):
        detail = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
        exc = APIException(detail=detail)

    if isinstance(exc, Http404):
        exc = APIException(detail="Not found")

    response = drf_exception_handler(exc, context)

    if response is None:
        logger.exception("Unhandled API exception", exc_info=exc)
        return Response(
            {
                "success": False,
                "message": STATUS_MESSAGES[status.HTTP_500_INTERNAL_SERVER_ERROR],
                "errors": [
                    {
                        "field": "non_field_errors",
                        "message": "An unexpected error occurred.",
                    }
                ],
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    data = response.data
    message = (
        _message_from_data(data)
        or STATUS_MESSAGES.get(response.status_code)
        or "Request failed"
    )
    if isinstance(exc, Throttled) and exc.wait:
        message = f"Too many requests. Try again in {exc.wait} seconds."
    elif isinstance(exc, PermissionDenied) and not isinstance(exc, APIException):
        message = STATUS_MESSAGES[status.HTTP_403_FORBIDDEN]

    response.data = {
        "success": False,
        "message": message,
        "errors": _flatten_errors(data),
    }
    return response
