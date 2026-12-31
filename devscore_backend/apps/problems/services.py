"""Transactional business logic for the recruiter problem bank."""

from __future__ import annotations

from typing import Any

from django.db import IntegrityError, transaction
from rest_framework.exceptions import NotFound, ValidationError

from apps.companies.models import Company
from apps.companies.services import ensure_company_active
from apps.core.models import UploadIntent
from apps.core.uploads import (
    consume_intent,
    image_url_or_none,
    lock_intent_for_attach,
    schedule_asset_deletion,
    verify_upload_for_attach,
)

from .models import (
    MAX_TEST_CASES,
    MCQOption,
    Problem,
    Tag,
    TestCase,
)
from .selectors import get_problem_for_company
from .serializers import (
    ProblemDetailSerializer,
    ProblemListItemSerializer,
    TestCaseSerializer,
    serialize_option,
    serialize_test_case,
)

STATEMENT_IMAGE_TRANSFORMATION: dict[str, Any] = {}


def normalize_tag_name(name: str) -> str:
    return " ".join(str(name).split())


def get_or_create_tag(name: str) -> Tag:
    cleaned = normalize_tag_name(name)
    if not cleaned:
        raise ValidationError({"tags": ["Tag names cannot be blank."]})
    existing = Tag.objects.filter(name__iexact=cleaned).first()
    if existing is not None:
        return existing
    try:
        with transaction.atomic():
            return Tag.objects.create(name=cleaned)
    except IntegrityError:
        existing = Tag.objects.filter(name__iexact=cleaned).first()
        if existing is not None:
            return existing
        raise


def resolve_tags(names: list[str]) -> list[Tag]:
    resolved: list[Tag] = []
    seen: set[str] = set()
    for raw_name in names:
        cleaned = normalize_tag_name(raw_name)
        if not cleaned:
            continue
        key = cleaned.casefold()
        if key in seen:
            continue
        seen.add(key)
        resolved.append(get_or_create_tag(cleaned))
    return resolved


def _new_image_public_ids(intents: list[UploadIntent]) -> list[str]:
    return [intent.public_id for intent in intents]


def build_statement_images_data(statement_images: Any) -> list[dict[str, Any]]:
    images: list[dict[str, Any]] = []
    if not isinstance(statement_images, list):
        return images
    for entry in statement_images:
        if not isinstance(entry, str) or not entry:
            continue
        url = image_url_or_none(entry, STATEMENT_IMAGE_TRANSFORMATION)
        if url:
            images.append({"url": url})
    return images


def _problem_counts(problem: Problem) -> tuple[list[Any], list[Any], int, int]:
    options = list(problem.options.all())
    test_cases = list(problem.test_cases.all())
    sample_count = sum(1 for case in test_cases if case.is_sample)
    hidden_count = len(test_cases) - sample_count
    return options, test_cases, sample_count, hidden_count


def build_problem_detail_data(problem: Problem) -> dict[str, Any]:
    options, test_cases, sample_count, hidden_count = _problem_counts(problem)
    return {
        "id": problem.id,
        "title": problem.title,
        "type": problem.type,
        "statement": problem.statement,
        "constraints": problem.constraints,
        "difficulty": problem.difficulty,
        "points": problem.points,
        "allowed_languages": problem.allowed_languages,
        "starter_code": problem.starter_code,
        "time_limit_ms": problem.time_limit_ms,
        "memory_limit_mb": problem.memory_limit_mb,
        "allow_multiple_answers": problem.allow_multiple_answers,
        "tags": [
            {"id": tag.id, "name": tag.name} for tag in problem.tags.all()
        ],
        "options": [serialize_option(option) for option in options],
        "test_cases": [serialize_test_case(case) for case in test_cases],
        "images": build_statement_images_data(problem.statement_images),
        "option_count": len(options),
        "test_case_count": len(test_cases),
        "sample_test_case_count": sample_count,
        "hidden_test_case_count": hidden_count,
        "created_at": problem.created_at,
        "updated_at": problem.updated_at,
    }


def serialize_problem_detail(problem: Problem) -> dict[str, Any]:
    return ProblemDetailSerializer(build_problem_detail_data(problem)).data


def serialize_problem_list_item(problem: Problem) -> dict[str, Any]:
    data = {
        "id": problem.id,
        "title": problem.title,
        "type": problem.type,
        "difficulty": problem.difficulty,
        "points": problem.points,
        "tags": [
            {"id": tag.id, "name": tag.name} for tag in problem.tags.all()
        ],
        "option_count": getattr(problem, "option_count", 0),
        "test_case_count": getattr(problem, "test_case_count", 0),
        "sample_test_case_count": getattr(
            problem, "sample_test_case_count", 0
        ),
        "hidden_test_case_count": getattr(
            problem, "hidden_test_case_count", 0
        ),
        "created_at": problem.created_at,
        "updated_at": problem.updated_at,
    }
    return ProblemListItemSerializer(data).data


def _verify_image_uploads(
    user: Any,
    upload_ids: list[Any],
) -> list[tuple[UploadIntent, Any]]:
    return [
        verify_upload_for_attach(
            user=user,
            upload_id=upload_id,
            purpose=UploadIntent.Purpose.PROBLEM_IMAGE,
            field_name="image_upload_ids",
        )
        for upload_id in upload_ids
    ]


def _lock_verified_intents(
    user: Any,
    verified: list[tuple[UploadIntent, Any]],
) -> list[UploadIntent]:
    return [
        lock_intent_for_attach(
            user=user,
            intent_id=intent.pk,
            purpose=UploadIntent.Purpose.PROBLEM_IMAGE,
            field_name="image_upload_ids",
        )
        for intent, _asset in verified
    ]


def _replace_options(
    problem: Problem,
    options: list[dict[str, Any]],
) -> None:
    MCQOption.objects.filter(problem=problem).delete()
    MCQOption.objects.bulk_create(
        [
            MCQOption(
                problem=problem,
                text=option["text"],
                is_correct=bool(option.get("is_correct", False)),
                order=index,
            )
            for index, option in enumerate(options)
        ]
    )


def _replace_test_cases(
    problem: Problem,
    test_cases: list[dict[str, Any]],
) -> None:
    TestCase.objects.filter(problem=problem).delete()
    TestCase.objects.bulk_create(
        [
            TestCase(
                problem=problem,
                input=case.get("input", ""),
                expected_output=case["expected_output"],
                is_sample=bool(case.get("is_sample", False)),
                weight=int(case.get("weight", 1)),
            )
            for case in test_cases
        ]
    )


def create_problem(
    user: Any,
    company: Company,
    validated_data: dict[str, Any],
) -> dict[str, Any]:
    ensure_company_active(company)
    data = dict(validated_data)
    image_upload_ids = list(data.pop("image_upload_ids", []) or [])
    verified_images = _verify_image_uploads(user, image_upload_ids)
    tags_names = list(data.get("tags", []) or [])
    problem_type = data["type"]

    with transaction.atomic():
        locked_company = Company.objects.select_for_update().get(pk=company.pk)
        ensure_company_active(locked_company)
        locked_intents = _lock_verified_intents(user, verified_images)
        tags = resolve_tags(tags_names)

        fields: dict[str, Any] = {
            "company": locked_company,
            "type": problem_type,
            "title": data["title"],
            "statement": data["statement"],
            "difficulty": data.get("difficulty", Problem.Difficulty.MEDIUM),
            "points": data["points"],
            "statement_images": _new_image_public_ids(locked_intents),
        }
        if problem_type == Problem.Type.CODING:
            fields.update(
                constraints=data.get("constraints", ""),
                allowed_languages=list(data.get("allowed_languages", [])),
                starter_code=dict(data.get("starter_code", {})),
                time_limit_ms=data.get("time_limit_ms", 2000),
                memory_limit_mb=data.get("memory_limit_mb", 256),
            )
        elif problem_type == Problem.Type.MCQ:
            fields["allow_multiple_answers"] = bool(
                data.get("allow_multiple_answers", False)
            )

        problem = Problem.objects.create(**fields)
        if tags:
            problem.tags.set(tags)
        if problem_type == Problem.Type.MCQ:
            _replace_options(problem, list(data.get("options", [])))
        elif problem_type == Problem.Type.CODING:
            _replace_test_cases(problem, list(data.get("test_cases", [])))

        for intent in locked_intents:
            consume_intent(intent, field_name="image_upload_ids")

        fresh = get_problem_for_company(locked_company, problem.pk)
        detail = serialize_problem_detail(fresh)

    return detail


def update_problem(
    user: Any,
    company: Company,
    problem: Problem,
    validated_data: dict[str, Any],
) -> dict[str, Any]:
    ensure_company_active(company)
    data = dict(validated_data)
    provided = set(data.keys())
    images_provided = "image_upload_ids" in provided
    image_upload_ids = list(data.pop("image_upload_ids", []) or [])
    verified_images = _verify_image_uploads(user, image_upload_ids)

    with transaction.atomic():
        locked_company = Company.objects.select_for_update().get(pk=company.pk)
        ensure_company_active(locked_company)
        try:
            locked_problem = Problem.objects.select_for_update().get(
                pk=problem.pk,
                company=locked_company,
            )
        except Problem.DoesNotExist:
            raise NotFound("Problem not found.")
        locked_intents = _lock_verified_intents(user, verified_images)

        if images_provided:
            previous_images = [
                item
                for item in (locked_problem.statement_images or [])
                if isinstance(item, str) and item
            ]
            new_images = _new_image_public_ids(locked_intents)
            new_image_set = set(new_images)
            removed_images = [
                public_id
                for public_id in previous_images
                if public_id not in new_image_set
            ]
            referenced_in_snapshots: set[str] = set()
            if removed_images:
                from apps.assessments.selectors import (
                    statement_image_ids_referenced_in_snapshots,
                )

                referenced_in_snapshots = (
                    statement_image_ids_referenced_in_snapshots(removed_images)
                )
            for public_id in removed_images:
                if public_id in referenced_in_snapshots:
                    continue
                schedule_asset_deletion(
                    public_id,
                    resource_type=UploadIntent.ResourceType.IMAGE,
                    delivery_type=UploadIntent.DeliveryType.UPLOAD,
                )
            locked_problem.statement_images = new_images

        for field in ("title", "statement", "difficulty", "points"):
            if field in data:
                setattr(locked_problem, field, data[field])
        if locked_problem.type == Problem.Type.CODING:
            for field in (
                "constraints",
                "allowed_languages",
                "starter_code",
                "time_limit_ms",
                "memory_limit_mb",
            ):
                if field in data:
                    setattr(locked_problem, field, data[field])
        elif locked_problem.type == Problem.Type.MCQ:
            if "allow_multiple_answers" in data:
                locked_problem.allow_multiple_answers = bool(
                    data["allow_multiple_answers"]
                )
        locked_problem.save()

        if "tags" in data:
            locked_problem.tags.set(resolve_tags(list(data["tags"])))
        if "options" in data:
            _replace_options(locked_problem, list(data["options"]))
        if "test_cases" in data:
            _replace_test_cases(locked_problem, list(data["test_cases"]))

        for intent in locked_intents:
            consume_intent(intent, field_name="image_upload_ids")

        fresh = get_problem_for_company(locked_company, locked_problem.pk)
        detail = serialize_problem_detail(fresh)

    return detail


def delete_problem(
    user: Any,
    company: Company,
    problem: Problem,
) -> None:
    ensure_company_active(company)
    with transaction.atomic():
        locked_company = Company.objects.select_for_update().get(pk=company.pk)
        ensure_company_active(locked_company)
        try:
            locked_problem = Problem.objects.select_for_update().get(
                pk=problem.pk,
                company=locked_company,
            )
        except Problem.DoesNotExist:
            raise NotFound("Problem not found.")
        locked_problem.delete()


def _locked_coding_problem(
    company: Company,
    problem: Problem,
) -> tuple[Company, Problem]:
    locked_company = Company.objects.select_for_update().get(pk=company.pk)
    ensure_company_active(locked_company)
    try:
        locked_problem = Problem.objects.select_for_update().get(
            pk=problem.pk,
            company=locked_company,
        )
    except Problem.DoesNotExist:
        raise NotFound("Problem not found.")
    if locked_problem.type != Problem.Type.CODING:
        raise ValidationError(
            {"type": ["Test cases are only allowed for coding problems."]}
        )
    return locked_company, locked_problem


def add_test_case(
    user: Any,
    company: Company,
    problem: Problem,
    validated_data: dict[str, Any],
) -> dict[str, Any]:
    ensure_company_active(company)
    if problem.type != Problem.Type.CODING:
        raise ValidationError(
            {"type": ["Test cases are only allowed for coding problems."]}
        )
    data = dict(validated_data)
    with transaction.atomic():
        _locked_company, locked_problem = _locked_coding_problem(
            company, problem
        )
        existing_count = TestCase.objects.filter(problem=locked_problem).count()
        if existing_count >= MAX_TEST_CASES:
            raise ValidationError(
                {
                    "test_cases": [
                        f"A problem can have at most {MAX_TEST_CASES} test cases."
                    ]
                }
            )
        test_case = TestCase.objects.create(
            problem=locked_problem,
            input=data.get("input", ""),
            expected_output=data["expected_output"],
            is_sample=bool(data.get("is_sample", False)),
            weight=int(data.get("weight", 1)),
        )
        return TestCaseSerializer(serialize_test_case(test_case)).data


def update_test_case(
    user: Any,
    company: Company,
    problem: Problem,
    test_case: TestCase,
    validated_data: dict[str, Any],
) -> dict[str, Any]:
    ensure_company_active(company)
    if problem.type != Problem.Type.CODING:
        raise ValidationError(
            {"type": ["Test cases are only allowed for coding problems."]}
        )
    data = dict(validated_data)
    with transaction.atomic():
        locked_company = Company.objects.select_for_update().get(pk=company.pk)
        ensure_company_active(locked_company)
        try:
            locked_problem = Problem.objects.select_for_update().get(
                pk=problem.pk,
                company=locked_company,
            )
            locked_case = TestCase.objects.select_for_update().get(
                pk=test_case.pk,
                problem=locked_problem,
            )
        except (Problem.DoesNotExist, TestCase.DoesNotExist):
            raise NotFound("Test case not found.")
        for field in ("input", "expected_output", "is_sample", "weight"):
            if field in data:
                setattr(locked_case, field, data[field])
        locked_case.save()
        return TestCaseSerializer(serialize_test_case(locked_case)).data


def delete_test_case(
    user: Any,
    company: Company,
    problem: Problem,
    test_case: TestCase,
) -> None:
    ensure_company_active(company)
    with transaction.atomic():
        locked_company = Company.objects.select_for_update().get(pk=company.pk)
        ensure_company_active(locked_company)
        try:
            locked_case = TestCase.objects.select_for_update().get(
                pk=test_case.pk,
                problem__pk=problem.pk,
                problem__company=locked_company,
            )
        except TestCase.DoesNotExist:
            raise NotFound("Test case not found.")
        locked_case.delete()
