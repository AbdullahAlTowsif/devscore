"""Abstract base models shared across DevScore apps."""

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class UUIDModel(models.Model):
    """Base model with a UUID primary key for records exposed in URLs."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimeStampedModel(UUIDModel):
    """Adds creation and update timestamps."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class UploadIntent(TimeStampedModel):
    """Server-issued upload intent that is verified and consumed on attach."""

    class Purpose(models.TextChoices):
        CANDIDATE_AVATAR = "candidate_avatar", "Candidate avatar"
        CANDIDATE_RESUME = "candidate_resume", "Candidate resume"
        COMPANY_LOGO = "company_logo", "Company logo"
        PROBLEM_IMAGE = "problem_image", "Problem statement image"

    class ResourceType(models.TextChoices):
        IMAGE = "image", "Image"
        RAW = "raw", "Raw"

    class DeliveryType(models.TextChoices):
        UPLOAD = "upload", "Upload"
        AUTHENTICATED = "authenticated", "Authenticated"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="upload_intents",
    )
    purpose = models.CharField(max_length=32, choices=Purpose.choices)
    public_id = models.CharField(max_length=255, unique=True)
    resource_type = models.CharField(
        max_length=20,
        choices=ResourceType.choices,
        default=ResourceType.IMAGE,
    )
    delivery_type = models.CharField(
        max_length=20,
        choices=DeliveryType.choices,
        default=DeliveryType.UPLOAD,
    )
    allowed_formats = models.JSONField(default=list)
    max_bytes = models.PositiveIntegerField()
    original_filename = models.CharField(max_length=255, blank=True)
    expires_at = models.DateTimeField(db_index=True)
    consumed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "purpose", "consumed_at"]),
        ]
        verbose_name = "Upload intent"
        verbose_name_plural = "Upload intents"

    def __str__(self) -> str:
        return f"{self.purpose} ({self.user_id})"

    @property
    def is_consumed(self) -> bool:
        return self.consumed_at is not None


class SoftDeleteQuerySet(models.QuerySet):
    """QuerySet that soft deletes instead of removing rows."""

    def delete(self):  # type: ignore[override]
        return self.update(deleted_at=timezone.now())

    def hard_delete(self):
        return super().delete()

    def alive(self):
        return self.filter(deleted_at__isnull=True)

    def deleted(self):
        return self.filter(deleted_at__isnull=False)


class SoftDeleteManager(models.Manager):
    """Default manager: hides soft-deleted rows."""

    def get_queryset(self) -> SoftDeleteQuerySet:
        return SoftDeleteQuerySet(self.model, using=self._db).filter(
            deleted_at__isnull=True
        )


class AllObjectsManager(models.Manager):
    """Escape hatch for admins and restore operations."""

    def get_queryset(self) -> SoftDeleteQuerySet:
        return SoftDeleteQuerySet(self.model, using=self._db)


class SoftDeleteModel(TimeStampedModel):
    """Adds ``deleted_at`` plus restore helpers."""

    deleted_at = models.DateTimeField(blank=True, null=True, db_index=True)

    objects = SoftDeleteManager()
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def delete(self, using=None, keep_parents=False):  # type: ignore[override]
        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at", "updated_at"], using=using)

    def hard_delete(self, using=None, keep_parents=False):
        return super().delete(using=using, keep_parents=keep_parents)

    def restore(self) -> None:
        self.deleted_at = None
        self.save(update_fields=["deleted_at", "updated_at"])
