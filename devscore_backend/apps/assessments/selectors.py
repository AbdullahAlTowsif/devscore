"""Company-scoped assessment reads, filters and snapshot content helpers."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, IntegerField, Prefetch, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce, Lower
from rest_framework.exceptions import NotFound

from apps.companies.models import Company
from apps.core.uploads import image_url_or_none
from apps.problems.models import MCQOption, Problem, TestCase
from apps.problems.selectors import TAG_ORDER

from .models import Assessment, AssessmentQuestion

ASSESSMENT_QUESTION_PREFETCH = Prefetch(
    "questions",
    queryset=AssessmentQuestion.objects.select_related("problem")
    .prefetch_related(
        Prefetch("problem__tags", queryset=TAG_ORDER),
        Prefetch(
            "problem__options",
            queryset=MCQOption.objects.order_by("order", "id"),
        ),
        Prefetch(
            "problem__test_cases",
            queryset=TestCase.objects.order_by("created_at", "id"),
        ),
    )
    .order_by("order", "id"),
)


def get_assessment_for_company(
    company: Company,
    assessment_id: Any,
) -> Assessment:
    """Return an owned, non-deleted assessment with ordered question content."""
    try:
        return (
            Assessment.objects.filter(company=company, pk=assessment_id)
            .select_related("company")
            .prefetch_related(ASSESSMENT_QUESTION_PREFETCH)
            .get()
        )
    except (
        Assessment.DoesNotExist,
        DjangoValidationError,
        ValueError,
        TypeError,
    ):
        raise NotFound("Assessment not found.")


def list_assessments_for_company(
    company: Company,
    filters: dict[str, Any],
) -> QuerySet[Assessment]:
    """Return filtered, sorted, annotated assessments scoped to one company."""
    queryset: QuerySet[Assessment] = (
        Assessment.objects.filter(company=company)
        .select_related("company")
        .annotate(
            question_count=Count("questions", distinct=True),
            total_points=Coalesce(
                Sum("questions__points"),
                Value(0),
                output_field=IntegerField(),
            ),
        )
    )

    search = (filters.get("search") or "").strip()
    if search:
        queryset = queryset.filter(
            Q(title__icontains=search) | Q(instructions__icontains=search)
        )
    if filters.get("status"):
        queryset = queryset.filter(status=filters["status"])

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
            "durationMinutes": "duration_minutes",
            "passMark": "pass_mark",
        }.get(sort_by, "created_at")
        if order == "desc":
            queryset = queryset.order_by(f"-{field}", "-id")
        else:
            queryset = queryset.order_by(field, "id")

    return queryset.distinct()


def build_problem_content_from_live(problem: Problem) -> dict[str, Any]:
    """Build recruiter-facing problem content from the current problem row."""
    tags = sorted(
        list(problem.tags.all()),
        key=lambda tag: (tag.name.casefold(), tag.name),
    )
    options = sorted(
        list(problem.options.all()),
        key=lambda option: (option.order, str(option.id)),
    )
    test_cases = sorted(
        list(problem.test_cases.all()),
        key=lambda case: (case.created_at, str(case.id)),
    )
    sample_count = sum(1 for case in test_cases if case.is_sample)
    images: list[dict[str, Any]] = []
    for public_id in problem.statement_images or []:
        if not isinstance(public_id, str) or not public_id:
            continue
        url = image_url_or_none(public_id, {})
        if url:
            images.append({"url": url})

    return {
        "id": str(problem.id),
        "title": problem.title,
        "type": problem.type,
        "statement": problem.statement,
        "constraints": problem.constraints,
        "difficulty": problem.difficulty,
        "points": problem.points,
        "allowed_languages": list(problem.allowed_languages or []),
        "starter_code": dict(problem.starter_code or {}),
        "time_limit_ms": problem.time_limit_ms,
        "memory_limit_mb": problem.memory_limit_mb,
        "allow_multiple_answers": problem.allow_multiple_answers,
        "tags": [{"id": str(tag.id), "name": tag.name} for tag in tags],
        "options": [
            {
                "id": str(option.id),
                "text": option.text,
                "is_correct": option.is_correct,
                "order": option.order,
            }
            for option in options
        ],
        "test_cases": [
            {
                "input": case.input,
                "expected_output": case.expected_output,
                "is_sample": case.is_sample,
                "weight": case.weight,
            }
            for case in test_cases
        ],
        "images": images,
        "option_count": len(options),
        "test_case_count": len(test_cases),
        "sample_test_case_count": sample_count,
        "hidden_test_case_count": len(test_cases) - sample_count,
    }


def build_problem_content_from_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Build recruiter-facing content from a frozen publish-time snapshot."""
    tags = [
        {"id": str(tag.get("id", "")), "name": tag.get("name", "")}
        for tag in snapshot.get("tags") or []
        if isinstance(tag, dict)
    ]
    options = [
        {
            "id": str(option.get("id", "")),
            "text": option.get("text", ""),
            "is_correct": bool(option.get("is_correct", False)),
            "order": int(option.get("order", 0)),
        }
        for option in snapshot.get("options") or []
        if isinstance(option, dict)
    ]
    test_cases = [
        {
            "input": case.get("input", ""),
            "expected_output": case.get("expected_output", ""),
            "is_sample": bool(case.get("is_sample", False)),
            "weight": int(case.get("weight", 1)),
        }
        for case in snapshot.get("test_cases") or []
        if isinstance(case, dict)
    ]
    sample_count = sum(1 for case in test_cases if case["is_sample"])
    images = [
        {"url": image["url"]}
        for image in snapshot.get("images") or []
        if isinstance(image, dict) and image.get("url")
    ]
    return {
        "id": str(snapshot.get("problem_id", "")),
        "title": snapshot.get("title", ""),
        "type": snapshot.get("type", ""),
        "statement": snapshot.get("statement", ""),
        "constraints": snapshot.get("constraints", ""),
        "difficulty": snapshot.get("difficulty", ""),
        "points": int(snapshot.get("points", 0)),
        "allowed_languages": list(snapshot.get("allowed_languages") or []),
        "starter_code": dict(snapshot.get("starter_code") or {}),
        "time_limit_ms": int(snapshot.get("time_limit_ms", 0)),
        "memory_limit_mb": int(snapshot.get("memory_limit_mb", 0)),
        "allow_multiple_answers": bool(
            snapshot.get("allow_multiple_answers", False)
        ),
        "tags": tags,
        "options": options,
        "test_cases": test_cases,
        "images": images,
        "option_count": len(options),
        "test_case_count": len(test_cases),
        "sample_test_case_count": sample_count,
        "hidden_test_case_count": len(test_cases) - sample_count,
    }


def build_question_output(question: AssessmentQuestion) -> dict[str, Any]:
    """Build the question representation, preferring snapshots when present."""
    snapshot = question.snapshot or {}
    if isinstance(snapshot, dict) and snapshot:
        content = build_problem_content_from_snapshot(snapshot)
        source = "snapshot"
    else:
        content = build_problem_content_from_live(question.problem)
        source = "live"
    return {
        "id": question.id,
        "problem_id": question.problem_id,
        "order": question.order,
        "points": question.points,
        "source": source,
        "problem": content,
    }


def statement_image_ids_referenced_in_snapshots(
    public_ids: list[str] | set[str],
) -> set[str]:
    """Return which public IDs are still referenced by any question snapshot."""
    wanted = {public_id for public_id in public_ids if public_id}
    if not wanted:
        return set()
    referenced: set[str] = set()
    snapshots = (
        AssessmentQuestion.objects.exclude(snapshot={})
        .filter(snapshot__has_key="images")
        .values_list("snapshot", flat=True)
    )
    for snapshot in snapshots.iterator():
        if not isinstance(snapshot, dict):
            continue
        for image in snapshot.get("images") or []:
            if not isinstance(image, dict):
                continue
            public_id = image.get("public_id")
            if public_id in wanted:
                referenced.add(public_id)
    return referenced
