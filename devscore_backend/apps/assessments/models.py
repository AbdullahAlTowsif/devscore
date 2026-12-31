"""Assessment and assessment-question models."""

from __future__ import annotations

from django.db import models

from apps.core.models import SoftDeleteModel, TimeStampedModel


class Assessment(SoftDeleteModel):
    """Recruiter-authored assessment with a strict linear status machine."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        CLOSED = "closed", "Closed"
        ARCHIVED = "archived", "Archived"

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="assessments",
    )
    title = models.CharField(max_length=200)
    instructions = models.TextField(max_length=10000, blank=True)
    duration_minutes = models.PositiveIntegerField(default=60)
    pass_mark = models.PositiveIntegerField(default=0)
    shuffle_questions = models.BooleanField(default=False)
    shuffle_options = models.BooleanField(default=False)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    published_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "status"]),
            models.Index(fields=["company", "deleted_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(duration_minutes__gt=0),
                name="assessment_duration_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(pass_mark__gte=0),
                name="assessment_pass_mark_nonnegative",
            ),
        ]
        verbose_name = "Assessment"
        verbose_name_plural = "Assessments"

    def __str__(self) -> str:
        return f"{self.title} ({self.status})"


class AssessmentQuestion(TimeStampedModel):
    """Ordered problem reference with a scoring weight and publish snapshot."""

    assessment = models.ForeignKey(
        Assessment,
        on_delete=models.CASCADE,
        related_name="questions",
    )
    problem = models.ForeignKey(
        "problems.Problem",
        on_delete=models.PROTECT,
        related_name="assessment_questions",
    )
    order = models.PositiveSmallIntegerField()
    points = models.PositiveIntegerField()
    snapshot = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["assessment", "order"],
                name="assessmentquestion_unique_order_per_assessment",
            ),
            models.CheckConstraint(
                condition=models.Q(order__gte=0),
                name="assessmentquestion_order_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(points__gt=0),
                name="assessmentquestion_points_positive",
            ),
        ]
        verbose_name = "Assessment question"
        verbose_name_plural = "Assessment questions"

    def __str__(self) -> str:
        return f"Question {self.order} for {self.assessment_id}"
