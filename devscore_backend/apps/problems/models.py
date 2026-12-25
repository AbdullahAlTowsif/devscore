"""Problem bank models: problems, tags, MCQ options and test cases."""

from __future__ import annotations

from django.db import models
from django.db.models.functions import Lower

from apps.core.models import SoftDeleteModel, TimeStampedModel, UUIDModel

LANGUAGE_CODES = ("python", "javascript", "java", "cpp")
MAX_PROBLEM_TAGS = 20
MIN_MCQ_OPTIONS = 2
MAX_MCQ_OPTIONS = 10
MAX_TEST_CASES = 50
MAX_STATEMENT_IMAGES = 5


class Tag(TimeStampedModel):
    """Global canonical label shared across company problem banks."""

    name = models.CharField(max_length=50)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="tag_name_ci_unique",
            ),
        ]
        verbose_name = "Tag"
        verbose_name_plural = "Tags"

    def __str__(self) -> str:
        return self.name


class Problem(SoftDeleteModel):
    """Recruiter-authored question scoped to a company and soft-deleted."""

    class Type(models.TextChoices):
        CODING = "coding", "Coding"
        MCQ = "mcq", "MCQ"
        WRITTEN = "written", "Written"

    class Difficulty(models.TextChoices):
        EASY = "easy", "Easy"
        MEDIUM = "medium", "Medium"
        HARD = "hard", "Hard"

    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
        related_name="problems",
    )
    type = models.CharField(
        max_length=20,
        choices=Type.choices,
        db_index=True,
    )
    title = models.CharField(max_length=200)
    statement = models.TextField(max_length=10000)
    constraints = models.TextField(max_length=5000, blank=True)
    difficulty = models.CharField(
        max_length=20,
        choices=Difficulty.choices,
        default=Difficulty.MEDIUM,
        db_index=True,
    )
    points = models.PositiveIntegerField()
    allowed_languages = models.JSONField(default=list)
    starter_code = models.JSONField(default=dict)
    time_limit_ms = models.PositiveIntegerField(default=2000)
    memory_limit_mb = models.PositiveIntegerField(default=256)
    allow_multiple_answers = models.BooleanField(default=False)
    statement_images = models.JSONField(default=list)
    tags = models.ManyToManyField(
        Tag,
        related_name="problems",
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "type"]),
            models.Index(fields=["company", "difficulty"]),
            models.Index(fields=["company", "deleted_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(points__gt=0),
                name="problem_points_positive",
            ),
        ]
        verbose_name = "Problem"
        verbose_name_plural = "Problems"

    def __str__(self) -> str:
        return f"{self.title} ({self.type})"


class MCQOption(UUIDModel):
    """Ordered answer option belonging to an MCQ problem."""

    problem = models.ForeignKey(
        Problem,
        on_delete=models.CASCADE,
        related_name="options",
    )
    text = models.CharField(max_length=1000)
    is_correct = models.BooleanField(default=False)
    order = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["order"]
        constraints = [
            models.UniqueConstraint(
                fields=["problem", "order"],
                name="mcqoption_unique_order_per_problem",
            ),
            models.CheckConstraint(
                condition=models.Q(order__gte=0),
                name="mcqoption_order_nonnegative",
            ),
        ]
        verbose_name = "MCQ option"
        verbose_name_plural = "MCQ options"

    def __str__(self) -> str:
        return f"Option {self.order} for {self.problem_id}"


class TestCase(TimeStampedModel):
    """Sample or hidden judge test case for a coding problem."""

    __test__ = False

    problem = models.ForeignKey(
        Problem,
        on_delete=models.CASCADE,
        related_name="test_cases",
    )
    input = models.TextField(blank=True)
    expected_output = models.TextField()
    is_sample = models.BooleanField(default=False, db_index=True)
    weight = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(weight__gt=0),
                name="testcase_weight_positive",
            ),
        ]
        verbose_name = "Test case"
        verbose_name_plural = "Test cases"

    def __str__(self) -> str:
        kind = "sample" if self.is_sample else "hidden"
        return f"{kind} case for {self.problem_id}"
