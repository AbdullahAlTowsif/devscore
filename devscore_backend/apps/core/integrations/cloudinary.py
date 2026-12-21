"""Isolated Cloudinary SDK boundary.

This is the only module that talks to the Cloudinary SDK. Credentials are
parsed explicitly from ``settings.CLOUDINARY_URL`` and passed per call so the
SDK's global configuration is never relied on. The API secret never leaves the
backend and is never included in errors or responses.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import unquote, urlparse

import cloudinary.api
import cloudinary.uploader
import cloudinary.utils
from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import APIException

logger = logging.getLogger(__name__)


class CloudinaryNotConfigured(APIException):
    status_code = 503
    default_detail = "File uploads are not configured on this server."
    default_code = "cloudinary_not_configured"


class CloudinaryServiceError(APIException):
    status_code = 502
    default_detail = "The file storage service is unavailable. Please try again."
    default_code = "cloudinary_unavailable"


class CloudinaryVerificationError(Exception):
    """Raised when a previously uploaded asset cannot be verified."""


@dataclass(frozen=True)
class CloudinaryCredentials:
    cloud_name: str
    api_key: str
    api_secret: str


@dataclass(frozen=True)
class SignedUpload:
    upload_url: str
    fields: dict[str, str]


@dataclass(frozen=True)
class VerifiedAsset:
    public_id: str
    format: str
    bytes: int
    resource_type: str
    delivery_type: str
    created_at: datetime | None


@dataclass(frozen=True)
class SignedUrl:
    url: str
    expires_at: datetime


def get_credentials() -> CloudinaryCredentials:
    """Parse ``cloudinary://api_key:api_secret@cloud_name`` explicitly."""
    raw = str(getattr(settings, "CLOUDINARY_URL", "") or "").strip()
    if not raw:
        raise CloudinaryNotConfigured()
    try:
        parsed = urlparse(raw)
    except ValueError:
        raise CloudinaryNotConfigured()
    cloud_name = (parsed.hostname or "").strip()
    api_key = unquote(parsed.username or "").strip()
    api_secret = unquote(parsed.password or "").strip()
    if parsed.scheme != "cloudinary" or not cloud_name or not api_key or not api_secret:
        raise CloudinaryNotConfigured()
    return CloudinaryCredentials(
        cloud_name=cloud_name,
        api_key=api_key,
        api_secret=api_secret,
    )


def _call_options(creds: CloudinaryCredentials) -> dict[str, str]:
    return {
        "cloud_name": creds.cloud_name,
        "api_key": creds.api_key,
        "api_secret": creds.api_secret,
    }


def sign_upload(
    *,
    public_id: str,
    resource_type: str,
    delivery_type: str,
    allowed_formats: list[str] | tuple[str, ...],
) -> SignedUpload:
    """Build signed public upload parameters for a direct browser upload."""
    creds = get_credentials()
    params = {
        "public_id": public_id,
        "timestamp": str(int(time.time())),
        "type": delivery_type,
        "allowed_formats": ",".join(allowed_formats),
    }
    signed = cloudinary.utils.sign_request(
        params,
        {"api_key": creds.api_key, "api_secret": creds.api_secret},
    )
    fields = {
        str(key): str(value)
        for key, value in signed.items()
        if value is not None and value != ""
    }
    upload_url = cloudinary.utils.cloudinary_api_url(
        "upload",
        resource_type=resource_type,
        cloud_name=creds.cloud_name,
        upload_prefix="https://api.cloudinary.com",
    )
    return SignedUpload(upload_url=str(upload_url), fields=fields)


def _parse_cloudinary_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, UTC)
    return parsed


def verify_asset(intent: Any) -> VerifiedAsset:
    """Fetch authoritative asset metadata from the Cloudinary Admin API."""
    creds = get_credentials()
    try:
        data = cloudinary.api.resource(
            intent.public_id,
            resource_type=intent.resource_type,
            type=intent.delivery_type,
            **_call_options(creds),
        )
    except cloudinary.api.NotFound as exc:
        raise CloudinaryVerificationError("Uploaded asset was not found.") from exc
    except Exception as exc:  # SDK/network/auth failures are upstream errors
        logger.warning(
            "Cloudinary verification request failed (%s).", type(exc).__name__
        )
        raise CloudinaryServiceError() from exc

    if not isinstance(data, dict):
        raise CloudinaryVerificationError("Unexpected asset metadata.")

    public_id = str(data.get("public_id", ""))
    resource_type = str(data.get("resource_type", "") or "")
    asset_format = str(data.get("format", "") or "").lower()
    if not asset_format and resource_type == "raw" and "." in public_id:
        # Cloudinary raw assets return format=None; the extension is part of
        # the stored public ID (e.g. ``....pdf``).
        asset_format = public_id.rsplit(".", 1)[-1].lower()

    return VerifiedAsset(
        public_id=public_id,
        format=asset_format,
        bytes=int(data.get("bytes") or 0),
        resource_type=resource_type,
        delivery_type=str(data.get("type", "") or ""),
        created_at=_parse_cloudinary_datetime(data.get("created_at")),
    )


def build_image_url(
    public_id: str,
    transformation: dict[str, Any] | str | None = None,
) -> str:
    """Build a public CDN URL for an avatar or company logo."""
    creds = get_credentials()
    options: dict[str, Any] = {
        "cloud_name": creds.cloud_name,
        "secure": True,
        "resource_type": "image",
        "type": "upload",
    }
    if transformation:
        options["transformation"] = transformation
    url, _ = cloudinary.utils.cloudinary_url(public_id, **options)
    return str(url)


def build_signed_resume_url(public_id: str, ttl: Any) -> SignedUrl:
    """Build a short-lived signed URL for a private (authenticated) resume."""
    creds = get_credentials()
    expires_at = (timezone.now() + ttl).replace(microsecond=0)
    url = cloudinary.utils.private_download_url(
        public_id,
        "pdf",
        type="authenticated",
        resource_type="raw",
        expires_at=int(expires_at.timestamp()),
        **_call_options(creds),
    )
    return SignedUrl(url=str(url), expires_at=expires_at)


def destroy_asset(
    public_id: str,
    *,
    resource_type: str,
    delivery_type: str,
) -> dict[str, Any]:
    """Delete an asset. Callers treat failures as best-effort."""
    creds = get_credentials()
    result = cloudinary.uploader.destroy(
        public_id,
        resource_type=resource_type,
        type=delivery_type,
        invalidate=True,
        **_call_options(creds),
    )
    return dict(result) if isinstance(result, dict) else {"result": result}
