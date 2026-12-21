"""Company profile and credit balance model."""

from __future__ import annotations

from django.conf import settings
from django.db import models

from apps.core.models import SoftDeleteModel


class Company(SoftDeleteModel):
    """Recruiter-owned company profile with a non-negative credit balance."""

    class Size(models.TextChoices):
        ONE_TO_TEN = "1-10", "1-10 employees"
        ELEVEN_TO_FIFTY = "11-50", "11-50 employees"
        FIFTY_ONE_TO_HUNDRED = "51-200", "51-200 employees"
        TWO_HUNDRED_ONE_TO_FIVE_HUNDRED = "201-500", "201-500 employees"
        FIVE_HUNDRED_ONE_TO_THOUSAND = "501-1000", "501-1000 employees"
        THOUSAND_PLUS = "1000+", "1000+ employees"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="company",
    )
    name = models.CharField(max_length=200, blank=True)
    logo_public_id = models.CharField(max_length=255, blank=True)
    website = models.URLField(max_length=255, blank=True)
    industry = models.CharField(max_length=100, blank=True)
    size = models.CharField(max_length=20, choices=Size.choices, blank=True)
    description = models.TextField(max_length=2000, blank=True)
    credit_balance = models.PositiveIntegerField(default=3)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Company"
        verbose_name_plural = "Companies"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(credit_balance__gte=0),
                name="company_credit_balance_nonnegative",
            ),
        ]

    def __str__(self) -> str:
        return self.name or f"Company of {self.owner_id}"
