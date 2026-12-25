"""Company-scoped read queries and filtering for the problem bank."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Prefetch, Q, QuerySet
from django.db.models.functions import Lower
from rest_framework.exceptions import NotFound

from apps.companies.models import Company

from .models import MCQOption, Problem, Tag, TestCase

TAG_ORDER = Tag.objects.order_by(Lower("name"), "name")

PROBLEM_DETAIL_PREFETCHES = (
    Prefetch("tags", queryset=TAG_ORDER),
    Prefetch(
        "options",
        queryset=MCQOption.objects.order_by("order", "id"),
    ),
    Prefetch(
        "test_cases",
        queryset=TestCase.objects.order_by("created_at", "id"),
    ),
)


def list_tags() -> QuerySet[Tag]:
    """Return global canonical tags sorted case-insensitively, bounded."""
    return TAG_ORDER[:500]


def get_problem_for_company(
    company: Company,
    problem_id: Any,
) -> Problem:
    """Return an owned, non-deleted problem with detail relations prefetched."""
    try:
        return (
            Problem.objects.filter(company=company, pk=problem_id)
            .select_related("company")
            .prefetch_related(*PROBLEM_DETAIL_PREFETCHES)
            .get()
        )
    except (
        Problem.DoesNotExist,
        DjangoValidationError,
        ValueError,
        TypeError,
    ):
        raise NotFound("Problem not found.")


def get_test_case_for_problem(
    problem: Problem,
    case_id: Any,
) -> TestCase:
    """Return a test case belonging to the already-owned problem."""
    try:
        return TestCase.objects.get(pk=case_id, problem=problem)
    except (
        TestCase.DoesNotExist,
        DjangoValidationError,
        ValueError,
        TypeError,
    ):
        raise NotFound("Test case not found.")


def list_problems_for_company(
    company: Company,
    filters: dict[str, Any],
) -> QuerySet[Problem]:
    """Return filtered, sorted, annotated problems scoped to one company."""
    queryset: QuerySet[Problem] = (
        Problem.objects.filter(company=company)
        .select_related("company")
        .prefetch_related(Prefetch("tags", queryset=TAG_ORDER))
        .annotate(
            option_count=Count("options", distinct=True),
            test_case_count=Count("test_cases", distinct=True),
            sample_test_case_count=Count(
                "test_cases",
                filter=Q(test_cases__is_sample=True),
                distinct=True,
            ),
            hidden_test_case_count=Count(
                "test_cases",
                filter=Q(test_cases__is_sample=False),
                distinct=True,
            ),
        )
    )

    search = (filters.get("search") or "").strip()
    if search:
        queryset = queryset.filter(
            Q(title__icontains=search)
            | Q(statement__icontains=search)
            | Q(tags__name__icontains=search)
        )
    if filters.get("type"):
        queryset = queryset.filter(type=filters["type"])
    if filters.get("difficulty"):
        queryset = queryset.filter(difficulty=filters["difficulty"])
    if filters.get("tag"):
        queryset = queryset.filter(tags__id=filters["tag"])

    sort_by = filters.get("sortBy", "createdAt")
    order = filters.get("order", "desc")
    if sort_by == "title":
        title_expr = Lower("title")
        if order == "desc":
            queryset = queryset.order_by(title_expr.desc(), "-id")
        else:
            queryset = queryset.order_by(title_expr.asc(), "id")
    else:
        field = {
            "createdAt": "created_at",
            "updatedAt": "updated_at",
            "points": "points",
        }.get(sort_by, "created_at")
        if order == "desc":
            queryset = queryset.order_by(f"-{field}", "-id")
        else:
            queryset = queryset.order_by(field, "id")

    return queryset.distinct()
