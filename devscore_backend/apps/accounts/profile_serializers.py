"""Serializers for candidate and company profile input/output."""

from __future__ import annotations

import re
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from rest_framework import serializers

from apps.core.serializers import StrictInputSerializerMixin

DATE_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
URL_VALIDATOR = URLValidator(schemes=["http", "https"])

MAX_SKILLS = 30
MAX_EXPERIENCE = 20
MAX_LINKS = 10
EXPERIENCE_KEYS = {"company", "title", "start_date", "end_date", "current", "description"}
LINK_KEYS = {"label", "url"}

CANDIDATE_PROTECTED_FIELDS = (
    "id",
    "user",
    "avatar_public_id",
    "resume_public_id",
    "resume_filename",
    "resume_bytes",
    "resume_uploaded_at",
    "avatar",
    "resume",
    "created_at",
    "updated_at",
)


def _clean_skills(value: Any) -> list[str]:
    if not isinstance(value, list):
        raise serializers.ValidationError("Skills must be a list of strings.")
    if len(value) > MAX_SKILLS:
        raise serializers.ValidationError(f"You can add up to {MAX_SKILLS} skills.")
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise serializers.ValidationError("Each skill must be a string.")
        skill = item.strip()
        if not skill:
            raise serializers.ValidationError("Skills cannot be empty.")
        if len(skill) > 50:
            raise serializers.ValidationError(
                "Each skill must be 50 characters or fewer."
            )
        key = skill.casefold()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(skill)
    return cleaned


def _required_text(
    value: Any,
    *,
    name: str,
    max_length: int,
) -> str:
    if not isinstance(value, str):
        raise serializers.ValidationError(f"{name} must be a string.")
    text = value.strip()
    if not text:
        raise serializers.ValidationError(f"{name} is required.")
    if len(text) > max_length:
        raise serializers.ValidationError(
            f"{name} must be {max_length} characters or fewer."
        )
    return text


def _clean_experience(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise serializers.ValidationError("Experience must be a list.")
    if len(value) > MAX_EXPERIENCE:
        raise serializers.ValidationError(
            f"You can add up to {MAX_EXPERIENCE} experience entries."
        )
    cleaned: list[dict[str, Any]] = []
    for entry in value:
        if not isinstance(entry, dict):
            raise serializers.ValidationError("Each experience entry must be an object.")
        unknown = set(entry) - EXPERIENCE_KEYS
        if unknown:
            raise serializers.ValidationError(
                "Experience entries contain unsupported fields."
            )
        company = _required_text(entry.get("company"), name="Company", max_length=120)
        title = _required_text(entry.get("title"), name="Title", max_length=120)

        description = entry.get("description", "")
        if description is None:
            description = ""
        if not isinstance(description, str):
            raise serializers.ValidationError("Description must be a string.")
        description = description.strip()
        if len(description) > 1000:
            raise serializers.ValidationError(
                "Description must be 1000 characters or fewer."
            )

        start_raw = entry.get("start_date")
        if not isinstance(start_raw, str) or not DATE_RE.match(start_raw.strip()):
            raise serializers.ValidationError(
                "Start date must use the YYYY-MM format."
            )
        start_date = start_raw.strip()

        current = entry.get("current", False)
        if not isinstance(current, bool):
            raise serializers.ValidationError("Current must be true or false.")

        end_raw = entry.get("end_date")
        end_date: str | None = None
        if end_raw is not None and end_raw != "":
            if not isinstance(end_raw, str) or not DATE_RE.match(end_raw.strip()):
                raise serializers.ValidationError(
                    "End date must use the YYYY-MM format."
                )
            end_date = end_raw.strip()

        if current:
            if end_date is not None:
                raise serializers.ValidationError(
                    "Current roles cannot have an end date."
                )
        else:
            if end_date is None:
                raise serializers.ValidationError(
                    "Provide an end date or mark the role as current."
                )
            if end_date < start_date:
                raise serializers.ValidationError(
                    "End date must be on or after the start date."
                )

        cleaned.append(
            {
                "company": company,
                "title": title,
                "start_date": start_date,
                "end_date": end_date,
                "current": current,
                "description": description,
            }
        )
    return cleaned


def _clean_links(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        raise serializers.ValidationError("Links must be a list.")
    if len(value) > MAX_LINKS:
        raise serializers.ValidationError(f"You can add up to {MAX_LINKS} links.")
    cleaned: list[dict[str, str]] = []
    for entry in value:
        if not isinstance(entry, dict):
            raise serializers.ValidationError("Each link must be an object.")
        unknown = set(entry) - LINK_KEYS
        if unknown:
            raise serializers.ValidationError(
                "Links contain unsupported fields."
            )
        label = _required_text(entry.get("label"), name="Label", max_length=50)
        raw_url = entry.get("url")
        if not isinstance(raw_url, str) or not raw_url.strip():
            raise serializers.ValidationError("Link URL is required.")
        url = raw_url.strip()
        if len(url) > 500:
            raise serializers.ValidationError("Link URL must be 500 characters or fewer.")
        if not url.lower().startswith(("http://", "https://")):
            raise serializers.ValidationError("Link URL must start with http:// or https://.")
        try:
            URL_VALIDATOR(url)
        except DjangoValidationError:
            raise serializers.ValidationError("Enter a valid link URL.")
        cleaned.append({"label": label, "url": url})
    return cleaned


class CandidateProfileUpdateSerializer(
    StrictInputSerializerMixin,
    serializers.Serializer,
):
    protected_fields = CANDIDATE_PROTECTED_FIELDS

    headline = serializers.CharField(
        max_length=160, required=False, allow_blank=True
    )
    bio = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
    )
    skills = serializers.JSONField(required=False)
    experience = serializers.JSONField(required=False)
    links = serializers.JSONField(required=False)
    avatar_upload_id = serializers.UUIDField(
        required=False, allow_null=True, write_only=True
    )
    resume_upload_id = serializers.UUIDField(
        required=False, allow_null=True, write_only=True
    )

    def validate_skills(self, value: Any) -> list[str]:
        return _clean_skills(value)

    def validate_experience(self, value: Any) -> list[dict[str, Any]]:
        return _clean_experience(value)

    def validate_links(self, value: Any) -> list[dict[str, str]]:
        return _clean_links(value)


class AvatarAssetSerializer(serializers.Serializer):
    url = serializers.URLField()


class ResumeAssetSerializer(serializers.Serializer):
    url = serializers.URLField()
    filename = serializers.CharField()
    bytes = serializers.IntegerField()
    uploaded_at = serializers.DateTimeField()
    expires_at = serializers.DateTimeField()


class CandidateProfileSerializer(serializers.Serializer):
    headline = serializers.CharField()
    bio = serializers.CharField()
    skills = serializers.ListField(child=serializers.CharField())
    experience = serializers.ListField(child=serializers.DictField())
    links = serializers.ListField(child=serializers.DictField())
    avatar = AvatarAssetSerializer(allow_null=True)
    resume = ResumeAssetSerializer(allow_null=True)
    updated_at = serializers.DateTimeField()
