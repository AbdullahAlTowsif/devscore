"""Reusable serializer validation helpers."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.core.models import UploadIntent


def validate_known_fields(
    serializer: serializers.Serializer,
    protected_fields: tuple[str, ...] = (),
) -> None:
    """Reject unknown or protected keys with field-specific 400 errors."""
    initial = getattr(serializer, "initial_data", None)
    if not isinstance(initial, dict):
        return
    allowed = set(serializer.fields)
    errors: dict[str, list[str]] = {}
    for field in initial:
        if field in allowed:
            continue
        if field in protected_fields:
            errors[field] = ["This field cannot be changed."]
        else:
            errors[field] = ["Unknown field."]
    if errors:
        raise serializers.ValidationError(errors)


class StrictInputSerializerMixin:
    """Positional serializer mixin that rejects unknown input fields."""

    protected_fields: tuple[str, ...] = ()

    def to_internal_value(self, data: Any) -> dict[str, Any]:
        validate_known_fields(self, self.protected_fields)
        return super().to_internal_value(data)  # type: ignore[misc]


class UploadSignatureSerializer(
    StrictInputSerializerMixin,
    serializers.Serializer,
):
    purpose = serializers.ChoiceField(choices=UploadIntent.Purpose.choices)
    filename = serializers.CharField(max_length=255)
    content_type = serializers.CharField(max_length=100)
    size_bytes = serializers.IntegerField(min_value=1)


class UploadSignatureResponseSerializer(serializers.Serializer):
    upload_id = serializers.UUIDField()
    upload_url = serializers.URLField()
    fields = serializers.DictField(child=serializers.CharField())
    expires_at = serializers.DateTimeField()
