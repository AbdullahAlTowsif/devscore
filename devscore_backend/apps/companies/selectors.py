"""Read queries for the companies app."""

from __future__ import annotations

from typing import Any

from .models import Company


def get_company_for_owner(user: Any) -> Company | None:
    return Company.objects.filter(owner=user).first()


def get_or_create_company_for_owner(user: Any) -> Company:
    """Return the recruiter's company, creating it lazily with 3 credits."""
    company, _ = Company.objects.get_or_create(owner=user)
    return company
