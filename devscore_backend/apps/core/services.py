"""Upload business logic exposed to views and profile apps."""

from __future__ import annotations

from typing import Any

from apps.core.uploads import create_upload_intent


def create_upload_signature(
    *,
    user: Any,
    purpose: str,
    filename: str,
    content_type: str,
    size_bytes: int,
) -> tuple[Any, dict[str, Any]]:
    """Create an UploadIntent and its signed Cloudinary upload parameters."""
    intent, payload = create_upload_intent(
        user=user,
        purpose=purpose,
        filename=filename,
        content_type=content_type,
        size_bytes=size_bytes,
    )
    return intent, {
        "upload_url": payload["upload_url"],
        "fields": payload["fields"],
        "expires_at": payload["expires_at"],
    }
