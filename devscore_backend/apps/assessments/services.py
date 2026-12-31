"""Transactional business logic for recruiter assessments."""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from apps.audit.services import record_audit
from apps.companies.models import Company
from apps.companies.services import ensure_company_active
from apps.core.exceptions import Conflict
from apps.core.uploads import image_url_or_none
from apps.problems.models import (
    MAX_MCQ_OPTIONS,
    MIN_MCQ_OPTIONS,
    MCQOption,
    Problem,
    TestCase,
)
from apps.problems.selectors import TAG_ORDER

from .models import Assessment, AssessmentQuestion
from .selectors import (
    build_question_output,
    get_assessment_for_company,
)
from .serializers import (
    AssessmentDetailSerializer,
    AssessmentListItemSerializer,
)

AUDIT_TARGET_TYPE = "assessment"

EDITABLE_STATUS_MESSAGE = "Only draft assessments can be edited."
DELETE_DRAFT_MESSAGE = "Only draft assessments can be deleted."


def _lock_company(company: Company) -> Company:
    locked_company = Company.objects.select_for_update().get(pk=company.pk)
    ensure_company_active(locked_company)
    return locked_company


def _lock_assessment(company: Company, assessment: Assessment) -> Assessment:
    try:
        return Assessment.objects.select_for_update().get(
            pk=assessment.pk,
            company=company,
        )
    except Assessment.DoesNotExist:
        raise NotFound("Assessment not found.")


def _require_draft(assessment: Assessment, message: str) -> None:
    if assessment.status != Assessment.Status.DRAFT:
        raise Conflict(message)


def serialize_assessment_list_item(assessment: Assessment) -> dict[str, Any]:
    question_count = getattr(assessment, "question_count", None)
    if question_count is None:
        question_count = assessment.questions.count()
    total_points = getattr(assessment, "total_points", None)
    if total_points is None:
        total_points = sum(
            question.points for question in assessment.questions.all()
        )
    data = {
        "id": assessment.id,
        "title": assessment.title,
        "status": assessment.status,
        "duration_minutes": assessment.duration_minutes,
        "pass_mark": assessment.pass_mark,
        "shuffle_questions": assessment.shuffle_questions,
        "shuffle_options": assessment.shuffle_options,
        "question_count": question_count,
        "total_points": total_points,
        "published_at": assessment.published_at,
        "closed_at": assessment.closed_at,
        "archived_at": assessment.archived_at,
        "created_at": assessment.created_at,
        "updated_at": assessment.updated_at,
    }
    return AssessmentListItemSerializer(data).data


def serialize_assessment_detail(assessment: Assessment) -> dict[str, Any]:
    questions = sorted(
        list(assessment.questions.all()),
        key=lambda question: (question.order, str(question.id)),
    )
    total_points = sum(question.points for question in questions)
    data = {
        "id": assessment.id,
        "title": assessment.title,
        "instructions": assessment.instructions,
        "status": assessment.status,
        "duration_minutes": assessment.duration_minutes,
        "pass_mark": assessment.pass_mark,
        "shuffle_questions": assessment.shuffle_questions,
        "shuffle_options": assessment.shuffle_options,
        "question_count": len(questions),
        "total_points": total_points,
        "published_at": assessment.published_at,
        "closed_at": assessment.closed_at,
        "archived_at": assessment.archived_at,
        "created_at": assessment.created_at,
        "updated_at": assessment.updated_at,
        "questions": [build_question_output(question) for question in questions],
    }
    return AssessmentDetailSerializer(data).data


def _fresh_detail(company: Company, assessment_id: Any) -> dict[str, Any]:
    fresh = get_assessment_for_company(company, assessment_id)
    return serialize_assessment_detail(fresh)


def create_assessment(
    user: Any,
    company: Company,
    validated_data: dict[str, Any],
    *,
    ip: str = "",
) -> dict[str, Any]:
    ensure_company_active(company)
    data = dict(validated_data)
    with transaction.atomic():
        locked_company = _lock_company(company)
        assessment = Assessment.objects.create(
            company=locked_company,
            title=data["title"],
            instructions=data.get("instructions", ""),
            duration_minutes=data.get("duration_minutes", 60),
            pass_mark=data.get("pass_mark", 0),
            shuffle_questions=bool(data.get("shuffle_questions", False)),
            shuffle_options=bool(data.get("shuffle_options", False)),
            status=Assessment.Status.DRAFT,
        )
        record_audit(
            actor=user,
            action="assessment.created",
            target_type=AUDIT_TARGET_TYPE,
            target_id=assessment.id,
            after={
                "title": assessment.title,
                "status": assessment.status,
                "duration_minutes": assessment.duration_minutes,
                "pass_mark": assessment.pass_mark,
            },
            ip=ip,
        )
        return _fresh_detail(locked_company, assessment.pk)


def update_assessment(
    user: Any,
    company: Company,
    assessment: Assessment,
    validated_data: dict[str, Any],
    *,
    ip: str = "",
) -> dict[str, Any]:
    ensure_company_active(company)
    with transaction.atomic():
        locked_company = _lock_company(company)
        locked = _lock_assessment(locked_company, assessment)
        _require_draft(locked, EDITABLE_STATUS_MESSAGE)
        for field in (
            "title",
            "instructions",
            "duration_minutes",
            "pass_mark",
            "shuffle_questions",
            "shuffle_options",
        ):
            if field in validated_data:
                setattr(locked, field, validated_data[field])
        locked.save()
        return _fresh_detail(locked_company, locked.pk)


def delete_assessment(
    user: Any,
    company: Company,
    assessment: Assessment,
    *,
    ip: str = "",
) -> None:
    ensure_company_active(company)
    with transaction.atomic():
        locked_company = _lock_company(company)
        locked = _lock_assessment(locked_company, assessment)
        _require_draft(locked, DELETE_DRAFT_MESSAGE)
        before = {
            "title": locked.title,
            "status": locked.status,
            "question_count": locked.questions.count(),
        }
        locked.delete()
        record_audit(
            actor=user,
            action="assessment.deleted",
            target_type=AUDIT_TARGET_TYPE,
            target_id=locked.id,
            before=before,
            after={"deleted": True},
            ip=ip,
        )


def _validate_question_problems(
    company: Company,
    questions: list[dict[str, Any]],
) -> list[Problem]:
    problem_ids = [item["problem_id"] for item in questions]
    if not problem_ids:
        return []
    problems = Problem.objects.filter(
        company=company,
        pk__in=problem_ids,
    ).in_bulk()
    errors: list[str] = []
    ordered: list[Problem] = []
    for index, item in enumerate(questions, start=1):
        problem = problems.get(item["problem_id"])
        if problem is None:
            errors.append(f"Question {index}: Problem not found.")
        else:
            ordered.append(problem)
    if errors:
        raise ValidationError({"questions": errors})
    return ordered


def set_assessment_questions(
    user: Any,
    company: Company,
    assessment: Assessment,
    questions_data: list[dict[str, Any]],
    *,
    ip: str = "",
) -> dict[str, Any]:
    ensure_company_active(company)
    with transaction.atomic():
        locked_company = _lock_company(company)
        locked = _lock_assessment(locked_company, assessment)
        _require_draft(locked, EDITABLE_STATUS_MESSAGE)
        problems = _validate_question_problems(locked_company, questions_data)
        AssessmentQuestion.objects.filter(assessment=locked).delete()
        rows: list[AssessmentQuestion] = []
        for index, (item, problem) in enumerate(
            zip(questions_data, problems, strict=True)
        ):
            provided_points = item.get("points")
            points = (
                int(provided_points)
                if provided_points is not None
                else problem.points
            )
            rows.append(
                AssessmentQuestion(
                    assessment=locked,
                    problem=problem,
                    order=index,
                    points=points,
                    snapshot={},
                )
            )
        AssessmentQuestion.objects.bulk_create(rows)
        return _fresh_detail(locked_company, locked.pk)


def _question_validation_queryset(assessment: Assessment):
    return (
        AssessmentQuestion.objects.select_for_update()
        .filter(assessment=assessment)
        .select_related("problem")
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
        .order_by("order", "id")
    )


def build_problem_snapshot(problem: Problem) -> dict[str, Any]:
    """Freeze the full recruiter-facing problem content for publish."""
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
    images: list[dict[str, Any]] = []
    for public_id in problem.statement_images or []:
        if not isinstance(public_id, str) or not public_id:
            continue
        url = image_url_or_none(public_id, {})
        if url:
            images.append({"url": url, "public_id": public_id})
    return {
        "problem_id": str(problem.id),
        "type": problem.type,
        "title": problem.title,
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
        "captured_at": timezone.now().isoformat(),
    }


def _validate_publish(
    company: Company,
    assessment: Assessment,
    questions: list[AssessmentQuestion],
) -> None:
    errors: dict[str, list[str]] = {}
    if assessment.duration_minutes <= 0:
        errors.setdefault("duration_minutes", []).append(
            "Duration must be greater than 0 minutes."
        )
    if not questions:
        errors.setdefault("questions", []).append(
            "Add at least one question before publishing."
        )
    total_points = sum(question.points for question in questions)
    if assessment.pass_mark <= 0:
        errors.setdefault("pass_mark", []).append(
            "Pass mark must be greater than 0."
        )
    elif assessment.pass_mark > total_points:
        errors.setdefault("pass_mark", []).append(
            f"Pass mark cannot exceed the total score ({total_points})."
        )

    for index, question in enumerate(questions, start=1):
        problem = question.problem
        if (
            problem is None
            or problem.deleted_at is not None
            or problem.company_id != company.id
        ):
            title = problem.title if problem is not None else "Unknown"
            errors.setdefault("questions", []).append(
                f"Question {index} ({title}): Source problem is missing or deleted."
            )
            continue
        label = f"Question {index} ({problem.title})"
        if problem.type == Problem.Type.CODING:
            cases = list(problem.test_cases.all())
            has_sample = any(case.is_sample for case in cases)
            has_hidden = any(not case.is_sample for case in cases)
            if not (has_sample and has_hidden):
                errors.setdefault("questions", []).append(
                    f"{label}: Coding problems need at least one sample and "
                    "one hidden test case."
                )
        elif problem.type == Problem.Type.MCQ:
            options = list(problem.options.all())
            correct_count = sum(1 for option in options if option.is_correct)
            valid_count = MIN_MCQ_OPTIONS <= len(options) <= MAX_MCQ_OPTIONS
            valid_answers = (
                correct_count >= 1
                if problem.allow_multiple_answers
                else correct_count == 1
            )
            if not (valid_count and valid_answers):
                errors.setdefault("questions", []).append(
                    f"{label}: MCQ problems need valid answer options with at "
                    "least one correct answer."
                )

    if errors:
        raise ValidationError(errors)


def publish_assessment(
    user: Any,
    company: Company,
    assessment: Assessment,
    *,
    ip: str = "",
) -> dict[str, Any]:
    ensure_company_active(company)
    with transaction.atomic():
        locked_company = _lock_company(company)
        locked = _lock_assessment(locked_company, assessment)
        if locked.status != Assessment.Status.DRAFT:
            raise Conflict("Assessment must be in draft status to publish.")
        questions = list(_question_validation_queryset(locked))
        _validate_publish(locked_company, locked, questions)

        for question in questions:
            question.snapshot = build_problem_snapshot(question.problem)
            question.save(update_fields=["snapshot", "updated_at"])

        total_points = sum(question.points for question in questions)
        locked.status = Assessment.Status.PUBLISHED
        locked.published_at = timezone.now()
        locked.save(update_fields=["status", "published_at", "updated_at"])
        record_audit(
            actor=user,
            action="assessment.published",
            target_type=AUDIT_TARGET_TYPE,
            target_id=locked.id,
            before={
                "status": "draft",
                "question_count": len(questions),
                "total_points": total_points,
            },
            after={
                "status": "published",
                "question_count": len(questions),
                "total_points": total_points,
                "snapshotted_questions": len(questions),
            },
            ip=ip,
        )
        return _fresh_detail(locked_company, locked.pk)


def close_assessment(
    user: Any,
    company: Company,
    assessment: Assessment,
    *,
    ip: str = "",
) -> dict[str, Any]:
    ensure_company_active(company)
    with transaction.atomic():
        locked_company = _lock_company(company)
        locked = _lock_assessment(locked_company, assessment)
        if locked.status != Assessment.Status.PUBLISHED:
            raise Conflict("Only published assessments can be closed.")
        locked.status = Assessment.Status.CLOSED
        locked.closed_at = timezone.now()
        locked.save(update_fields=["status", "closed_at", "updated_at"])
        record_audit(
            actor=user,
            action="assessment.closed",
            target_type=AUDIT_TARGET_TYPE,
            target_id=locked.id,
            before={"status": "published"},
            after={"status": "closed"},
            ip=ip,
        )
        return _fresh_detail(locked_company, locked.pk)


def archive_assessment(
    user: Any,
    company: Company,
    assessment: Assessment,
    *,
    ip: str = "",
) -> dict[str, Any]:
    ensure_company_active(company)
    with transaction.atomic():
        locked_company = _lock_company(company)
        locked = _lock_assessment(locked_company, assessment)
        if locked.status != Assessment.Status.CLOSED:
            raise Conflict("Only closed assessments can be archived.")
        locked.status = Assessment.Status.ARCHIVED
        locked.archived_at = timezone.now()
        locked.save(update_fields=["status", "archived_at", "updated_at"])
        record_audit(
            actor=user,
            action="assessment.archived",
            target_type=AUDIT_TARGET_TYPE,
            target_id=locked.id,
            before={"status": "closed"},
            after={"status": "archived"},
            ip=ip,
        )
        return _fresh_detail(locked_company, locked.pk)


def duplicate_assessment(
    user: Any,
    company: Company,
    assessment: Assessment,
    *,
    ip: str = "",
) -> dict[str, Any]:
    ensure_company_active(company)
    with transaction.atomic():
        locked_company = _lock_company(company)
        source = _lock_assessment(locked_company, assessment)
        source_questions = list(
            AssessmentQuestion.objects.filter(assessment=source)
            .order_by("order", "id")
            .values_list("problem_id", "order", "points", "snapshot")
        )
        new_assessment = Assessment.objects.create(
            company=locked_company,
            title=source.title,
            instructions=source.instructions,
            duration_minutes=source.duration_minutes,
            pass_mark=source.pass_mark,
            shuffle_questions=source.shuffle_questions,
            shuffle_options=source.shuffle_options,
            status=Assessment.Status.DRAFT,
        )
        AssessmentQuestion.objects.bulk_create(
            [
                AssessmentQuestion(
                    assessment=new_assessment,
                    problem_id=problem_id,
                    order=order,
                    points=points,
                    snapshot=dict(snapshot) if snapshot else {},
                )
                for problem_id, order, points, snapshot in source_questions
            ]
        )
        record_audit(
            actor=user,
            action="assessment.duplicated",
            target_type=AUDIT_TARGET_TYPE,
            target_id=new_assessment.id,
            before={
                "source_id": str(source.id),
                "source_status": source.status,
            },
            after={
                "assessment_id": str(new_assessment.id),
                "status": new_assessment.status,
                "question_count": len(source_questions),
            },
            ip=ip,
        )
        return _fresh_detail(locked_company, new_assessment.pk)
