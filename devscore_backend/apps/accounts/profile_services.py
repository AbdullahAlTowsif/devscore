"""Candidate profile selectors and services."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import CandidateProfile
from apps.accounts.profile_serializers import CandidateProfileSerializer
from apps.core.integrations import cloudinary as cloudinary_adapter
from apps.core.models import UploadIntent
from apps.core.uploads import (
    AVATAR_TRANSFORMATION,
    consume_intent,
    image_url_or_none,
    lock_intent_for_attach,
    schedule_asset_deletion,
    verify_upload_for_attach,
)

PROFILE_TEXT_FIELDS = ("headline", "bio", "skills", "experience", "links")


def get_or_create_candidate_profile(user: Any) -> CandidateProfile:
    """Return the candidate profile, creating it lazily for legacy accounts."""
    profile, _ = CandidateProfile.objects.get_or_create(user=user)
    return profile


def build_candidate_profile_data(profile: CandidateProfile) -> dict[str, Any]:
    avatar_url = image_url_or_none(
        profile.avatar_public_id,
        AVATAR_TRANSFORMATION,
    )
    resume = None
    if profile.resume_public_id:
        signed = cloudinary_adapter.build_signed_resume_url(
            profile.resume_public_id,
            settings.RESUME_SIGNED_URL_TTL,
        )
        resume = {
            "url": signed.url,
            "filename": profile.resume_filename,
            "bytes": profile.resume_bytes,
            "uploaded_at": profile.resume_uploaded_at,
            "expires_at": signed.expires_at,
        }
    return {
        "headline": profile.headline,
        "bio": profile.bio,
        "skills": profile.skills or [],
        "experience": profile.experience or [],
        "links": profile.links or [],
        "avatar": {"url": avatar_url} if avatar_url else None,
        "resume": resume,
        "updated_at": profile.updated_at,
    }


def serialize_candidate_profile(profile: CandidateProfile) -> dict[str, Any]:
    return CandidateProfileSerializer(build_candidate_profile_data(profile)).data


def update_candidate_profile(
    user: Any,
    validated_data: dict[str, Any],
) -> dict[str, Any]:
    """Update profile fields and verify/attach/detach any upload IDs.

    Returns the serialized profile so URL signing failures roll back the
    transaction together with the stored asset references.
    """
    data = dict(validated_data)
    avatar_action_present = "avatar_upload_id" in data
    avatar_upload_id = data.pop("avatar_upload_id", None)
    resume_action_present = "resume_upload_id" in data
    resume_upload_id = data.pop("resume_upload_id", None)

    profile = get_or_create_candidate_profile(user)

    verified_avatar = None
    if avatar_action_present and avatar_upload_id is not None:
        verified_avatar = verify_upload_for_attach(
            user=user,
            upload_id=avatar_upload_id,
            purpose=UploadIntent.Purpose.CANDIDATE_AVATAR,
            field_name="avatar_upload_id",
        )
    verified_resume = None
    if resume_action_present and resume_upload_id is not None:
        verified_resume = verify_upload_for_attach(
            user=user,
            upload_id=resume_upload_id,
            purpose=UploadIntent.Purpose.CANDIDATE_RESUME,
            field_name="resume_upload_id",
        )

    with transaction.atomic():
        locked = CandidateProfile.objects.select_for_update().get(pk=profile.pk)

        avatar_intent = None
        if verified_avatar is not None:
            avatar_intent = lock_intent_for_attach(
                user=user,
                intent_id=verified_avatar[0].pk,
                purpose=UploadIntent.Purpose.CANDIDATE_AVATAR,
                field_name="avatar_upload_id",
            )
        resume_intent = None
        if verified_resume is not None:
            resume_intent = lock_intent_for_attach(
                user=user,
                intent_id=verified_resume[0].pk,
                purpose=UploadIntent.Purpose.CANDIDATE_RESUME,
                field_name="resume_upload_id",
            )

        for field in PROFILE_TEXT_FIELDS:
            if field in data:
                setattr(locked, field, data[field])

        if avatar_action_present:
            previous_avatar = locked.avatar_public_id
            if avatar_upload_id is None:
                locked.avatar_public_id = ""
                schedule_asset_deletion(
                    previous_avatar,
                    resource_type=UploadIntent.ResourceType.IMAGE,
                    delivery_type=UploadIntent.DeliveryType.UPLOAD,
                )
            else:
                assert avatar_intent is not None
                if previous_avatar and previous_avatar != avatar_intent.public_id:
                    schedule_asset_deletion(
                        previous_avatar,
                        resource_type=UploadIntent.ResourceType.IMAGE,
                        delivery_type=UploadIntent.DeliveryType.UPLOAD,
                    )
                locked.avatar_public_id = avatar_intent.public_id

        if resume_action_present:
            previous_resume = locked.resume_public_id
            if resume_upload_id is None:
                locked.resume_public_id = ""
                locked.resume_filename = ""
                locked.resume_bytes = None
                locked.resume_uploaded_at = None
                schedule_asset_deletion(
                    previous_resume,
                    resource_type=UploadIntent.ResourceType.RAW,
                    delivery_type=UploadIntent.DeliveryType.AUTHENTICATED,
                )
            else:
                assert resume_intent is not None
                assert verified_resume is not None
                if previous_resume and previous_resume != resume_intent.public_id:
                    schedule_asset_deletion(
                        previous_resume,
                        resource_type=UploadIntent.ResourceType.RAW,
                        delivery_type=UploadIntent.DeliveryType.AUTHENTICATED,
                    )
                locked.resume_public_id = resume_intent.public_id
                locked.resume_filename = resume_intent.original_filename
                locked.resume_bytes = verified_resume[1].bytes
                locked.resume_uploaded_at = timezone.now()

        locked.save()

        if avatar_intent is not None:
            consume_intent(avatar_intent, field_name="avatar_upload_id")
        if resume_intent is not None:
            consume_intent(resume_intent, field_name="resume_upload_id")

        return build_candidate_profile_data(locked)
