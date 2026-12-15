"""Standard API response renderer."""

from typing import Any

from rest_framework.renderers import JSONRenderer


class ApiJSONRenderer(JSONRenderer):
    """Wrap DRF responses in the project envelope.

    Views and the exception handler may already return an envelope; those are
    passed through unchanged.
    """

    def render(
        self,
        data: Any,
        accepted_media_type: str | None = None,
        renderer_context: dict[str, Any] | None = None,
    ) -> bytes:
        response = (renderer_context or {}).get("response")
        status_code = getattr(response, "status_code", 200)
        message = getattr(response, "message", None)

        if isinstance(data, dict) and "success" in data and "message" in data:
            payload = data
        elif status_code >= 400:
            payload = {
                "success": False,
                "message": message or "Something went wrong",
                "errors": data if isinstance(data, list) else [],
            }
        else:
            payload = {
                "success": True,
                "message": message or "Operation successful",
                "data": {} if data is None else data,
            }

        return super().render(payload, accepted_media_type, renderer_context)
