"""Upload intent signing, server-side verification and attach helpers."""

from __future__ import annotations

import logging
import posixpath
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.core.integrations import cloudinary as cloudinary_adapter
from apps.core.integrations.cloudinary import VerifiedAsset
from apps.core.models import UploadIntent

logger = logging.getLogger(__name__)

GENERIC_UPLOAD_ERROR = "This upload ID is invalid or has expired."
UNVERIFIED_UPLOAD_ERROR = "The uploaded file could not be verified."

AVATAR_TRANSFORMATION = {"width": 256, "height": 256, "crop": "fill", "gravity": "face"}
LOGO_TRANSFORMATION = {"width": 256, "height": 256, "crop": "fit"}

IMAGE_CONTENT_TYPES = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
}
PDF_CONTENT_TYPES = {"pdf": "application/pdf"}


@dataclass(frozen=True)
class UploadPolicy:
    purpose: str
    role: str
    resource_type: str
    delivery_type: str
    allowed_formats: tuple[str, ...]
    max_bytes: int
    content_types: dict[str, str]


def get_upload_policy(purpose: str) -> UploadPolicy:
    """Return the server-side policy for an upload purpose."""
    if purpose in (
        UploadIntent.Purpose.CANDIDATE_AVATAR,
        UploadIntent.Purpose.COMPANY_LOGO,
        UploadIntent.Purpose.PROBLEM_IMAGE,
    ):
        formats = tuple(str(item).lower() for item in settings.UPLOAD_IMAGE_FORMATS)
        return UploadPolicy(
            purpose=purpose,
            role=(
                "candidate"
                if purpose == UploadIntent.Purpose.CANDIDATE_AVATAR
                else "recruiter"
            ),
            resource_type=UploadIntent.ResourceType.IMAGE,
            delivery_type=UploadIntent.DeliveryType.UPLOAD,
            allowed_formats=formats,
            max_bytes=settings.UPLOAD_MAX_IMAGE_BYTES,
            content_types={
                fmt: IMAGE_CONTENT_TYPES[fmt]
                for fmt in formats
                if fmt in IMAGE_CONTENT_TYPES
            },
        )
    if purpose == UploadIntent.Purpose.CANDIDATE_RESUME:
        formats = tuple(str(item).lower() for item in settings.UPLOAD_PDF_FORMATS)
        return UploadPolicy(
            purpose=purpose,
            role="candidate",
            resource_type=UploadIntent.ResourceType.RAW,
            delivery_type=UploadIntent.DeliveryType.AUTHENTICATED,
            allowed_formats=formats,
            max_bytes=settings.UPLOAD_MAX_PDF_BYTES,
            content_types={
                fmt: PDF_CONTENT_TYPES[fmt]
                for fmt in formats
                if fmt in PDF_CONTENT_TYPES
            },
        )
    raise ValidationError({"purpose": ["Unsupported upload purpose."]})


def sanitize_filename(filename: str) -> str:
    """Keep only the basename of a declared filename, for display."""
    normalized = (filename or "").replace("\\", "/")
    base = posixpath.basename(normalized).strip()
    return base[:255]


def create_upload_intent(
    *,
    user: Any,
    purpose: str,
    filename: str,
    content_type: str,
    size_bytes: int,
) -> tuple[UploadIntent, dict[str, Any]]:
    """Validate the declaration, persist an intent and return signed params."""
    policy = get_upload_policy(purpose)
    if getattr(user, "role", None) != policy.role:
        raise ValidationError(
            {"purpose": ["This upload purpose is not available for your role."]}
        )

    if "\x00" in (filename or ""):
        raise ValidationError({"filename": ["Enter a valid file name."]})
    sanitized = sanitize_filename(filename)
    if not sanitized or sanitized in {".", ".."} or len(sanitized) > 255:
        raise ValidationError({"filename": ["Enter a valid file name."]})
    extension = sanitized.rsplit(".", 1)[-1].lower() if "." in sanitized else ""
    if extension not in policy.allowed_formats:
        raise ValidationError({"filename": ["This file type is not allowed."]})
    expected_content_type = policy.content_types.get(extension)
    normalized_content_type = (content_type or "").split(";")[0].strip().lower()
    if not expected_content_type or normalized_content_type != expected_content_type:
        raise ValidationError(
            {"content_type": ["The file type does not match the file name."]}
        )
    if size_bytes <= 0:
        raise ValidationError({"size_bytes": ["File size must be greater than zero."]})
    if size_bytes > policy.max_bytes:
        max_mb = policy.max_bytes // (1024 * 1024)
        raise ValidationError(
            {"size_bytes": [f"File is too large. The maximum size is {max_mb} MB."]}
        )

    public_id = f"devscore/{purpose}/{user.id}/{uuid.uuid4().hex}"
    if policy.resource_type == UploadIntent.ResourceType.RAW:
        # Cloudinary raw assets include the file extension in their public ID.
        public_id = f"{public_id}.{extension}"
    signed = cloudinary_adapter.sign_upload(
        public_id=public_id,
        resource_type=policy.resource_type,
        delivery_type=policy.delivery_type,
        allowed_formats=policy.allowed_formats,
    )
    now = timezone.now()
    intent = UploadIntent.objects.create(
        user=user,
        purpose=purpose,
        public_id=public_id,
        resource_type=policy.resource_type,
        delivery_type=policy.delivery_type,
        allowed_formats=list(policy.allowed_formats),
        max_bytes=policy.max_bytes,
        original_filename=sanitized,
        expires_at=now + settings.UPLOAD_INTENT_TTL,
    )
    payload = {
        "upload_id": intent.id,
        "upload_url": signed.upload_url,
        "fields": signed.fields,
        "expires_at": intent.expires_at,
    }
    return intent, payload


def verify_upload_for_attach(
    *,
    user: Any,
    upload_id: Any,
    purpose: str,
    field_name: str,
) -> tuple[UploadIntent, VerifiedAsset]:
    """Pre-check an intent and verify the uploaded asset with Cloudinary.

    The network call happens outside any database transaction. The caller must
    later lock and re-check the intent inside the attach transaction.
    """
    now = timezone.now()
    try:
        intent = UploadIntent.objects.filter(
            pk=upload_id,
            user=user,
            purpose=purpose,
        ).first()
    except (ValueError, TypeError):
        intent = None
    if (
        intent is None
        or intent.consumed_at is not None
        or intent.expires_at <= now
    ):
        raise ValidationError({field_name: [GENERIC_UPLOAD_ERROR]})

    try:
        asset = cloudinary_adapter.verify_asset(intent)
    except cloudinary_adapter.CloudinaryVerificationError:
        raise ValidationError({field_name: [UNVERIFIED_UPLOAD_ERROR]})

    problem = _validate_asset_metadata(intent, asset, now)
    if problem:
        raise ValidationError({field_name: [problem]})
    return intent, asset


def _validate_asset_metadata(
    intent: UploadIntent,
    asset: VerifiedAsset,
    now: Any,
) -> str | None:
    if asset.public_id != intent.public_id:
        return UNVERIFIED_UPLOAD_ERROR
    if (
        asset.resource_type != intent.resource_type
        or asset.delivery_type != intent.delivery_type
    ):
        return UNVERIFIED_UPLOAD_ERROR
    allowed_formats = [str(item).lower() for item in (intent.allowed_formats or [])]
    if asset.format.lower() not in allowed_formats:
        return "The uploaded file type is not allowed."
    if asset.bytes <= 0 or asset.bytes > intent.max_bytes:
        return "The uploaded file exceeds the allowed size."
    if asset.created_at is None:
        return UNVERIFIED_UPLOAD_ERROR
    tolerance = timedelta(minutes=1)
    if (
        asset.created_at < intent.created_at - tolerance
        or asset.created_at > now + tolerance
    ):
        return UNVERIFIED_UPLOAD_ERROR
    return None


def lock_intent_for_attach(
    *,
    user: Any,
    intent_id: Any,
    purpose: str,
    field_name: str,
) -> UploadIntent:
    """Lock and re-check an intent inside an open atomic block."""
    now = timezone.now()
    intent = (
        UploadIntent.objects.select_for_update()
        .filter(pk=intent_id, user=user, purpose=purpose)
        .first()
    )
    if (
        intent is None
        or intent.consumed_at is not None
        or intent.expires_at <= now
    ):
        raise ValidationError({field_name: [GENERIC_UPLOAD_ERROR]})
    return intent


def consume_intent(intent: UploadIntent, *, field_name: str) -> None:
    """Mark a locked intent consumed exactly once."""
    now = timezone.now()
    updated = UploadIntent.objects.filter(
        pk=intent.pk,
        consumed_at__isnull=True,
    ).update(consumed_at=now)
    if updated != 1:
        raise ValidationError({field_name: [GENERIC_UPLOAD_ERROR]})
    intent.consumed_at = now


def schedule_asset_deletion(
    public_id: str,
    *,
    resource_type: str,
    delivery_type: str,
) -> None:
    """Delete a replaced/removed asset best-effort after the DB commits."""
    if not public_id:
        return

    def _destroy() -> None:
        try:
            cloudinary_adapter.destroy_asset(
                public_id,
                resource_type=resource_type,
                delivery_type=delivery_type,
            )
        except Exception as exc:  # cleanup must never fail the user request
            logger.warning(
                "Best-effort Cloudinary cleanup failed (%s).",
                type(exc).__name__,
            )

    transaction.on_commit(_destroy)


def image_url_or_none(
    public_id: str,
    transformation: dict[str, Any] | str,
) -> str | None:
    if not public_id:
        return None
    return cloudinary_adapter.build_image_url(public_id, transformation)
