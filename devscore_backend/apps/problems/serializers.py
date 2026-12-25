"""Strict input validation and output serializers for the problem bank."""

from __future__ import annotations

import uuid
from typing import Any

from rest_framework import serializers

from apps.core.serializers import StrictInputSerializerMixin

from .models import (
    LANGUAGE_CODES,
    MAX_MCQ_OPTIONS,
    MAX_PROBLEM_TAGS,
    MAX_STATEMENT_IMAGES,
    MAX_TEST_CASES,
    MIN_MCQ_OPTIONS,
    MCQOption,
    Problem,
    TestCase,
)

MAX_TITLE_LENGTH = 200
MAX_TAG_LENGTH = 50
MAX_STATEMENT_LENGTH = 10000
MAX_CONSTRAINTS_LENGTH = 5000
MAX_OPTION_TEXT_LENGTH = 1000
MAX_TEST_INPUT_LENGTH = 5000
MAX_TEST_OUTPUT_LENGTH = 5000
MAX_STARTER_CODE_LENGTH = 10000
MIN_POINTS = 1
MAX_POINTS = 1000
MIN_TIME_LIMIT_MS = 100
MAX_TIME_LIMIT_MS = 10000
DEFAULT_TIME_LIMIT_MS = 2000
MIN_MEMORY_LIMIT_MB = 16
MAX_MEMORY_LIMIT_MB = 512
DEFAULT_MEMORY_LIMIT_MB = 256
MIN_WEIGHT = 1
MAX_WEIGHT = 100
LIST_SORT_FIELDS = ("createdAt", "updatedAt", "title", "points")
LIST_ORDER_VALUES = ("asc", "desc")

PROBLEM_PROTECTED_FIELDS = (
    "id",
    "company",
    "deleted_at",
    "created_at",
    "updated_at",
    "images",
    "statement_images",
    "option_count",
    "test_case_count",
    "sample_test_case_count",
    "hidden_test_case_count",
)


def _first_message(detail: Any) -> str:
    if isinstance(detail, dict):
        for value in detail.values():
            message = _first_message(value)
            if message:
                return message
        return "Invalid value."
    if isinstance(detail, (list, tuple)):
        if detail:
            return _first_message(detail[0])
        return "Invalid value."
    return str(detail)


def _format_serializer_errors(errors: Any) -> str:
    if not isinstance(errors, dict):
        return _first_message(errors)
    parts: list[str] = []
    for field, detail in errors.items():
        message = _first_message(detail)
        if field == "non_field_errors":
            parts.append(message)
        else:
            parts.append(f"{field}: {message}")
    return "; ".join(parts)


class MCQOptionInputSerializer(StrictInputSerializerMixin, serializers.Serializer):
    protected_fields = ("id", "order", "problem")

    text = serializers.CharField(max_length=MAX_OPTION_TEXT_LENGTH)
    is_correct = serializers.BooleanField(required=False, default=False)


class TestCaseInputSerializer(StrictInputSerializerMixin, serializers.Serializer):
    protected_fields = ("id", "problem", "created_at", "updated_at")

    input = serializers.CharField(
        max_length=MAX_TEST_INPUT_LENGTH,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
        default="",
    )
    expected_output = serializers.CharField(
        max_length=MAX_TEST_OUTPUT_LENGTH,
        trim_whitespace=False,
    )
    is_sample = serializers.BooleanField(required=False, default=False)
    weight = serializers.IntegerField(
        min_value=MIN_WEIGHT,
        max_value=MAX_WEIGHT,
        required=False,
        default=1,
    )

    def validate_expected_output(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Expected output cannot be blank.")
        return value


class TestCaseUpdateInputSerializer(StrictInputSerializerMixin, serializers.Serializer):
    protected_fields = ("id", "problem", "created_at", "updated_at")

    input = serializers.CharField(
        max_length=MAX_TEST_INPUT_LENGTH,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
    )
    expected_output = serializers.CharField(
        max_length=MAX_TEST_OUTPUT_LENGTH,
        required=False,
        trim_whitespace=False,
    )
    is_sample = serializers.BooleanField(required=False)
    weight = serializers.IntegerField(
        min_value=MIN_WEIGHT,
        max_value=MAX_WEIGHT,
        required=False,
    )

    def validate_expected_output(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Expected output cannot be blank.")
        return value


def _parse_options(
    raw_options: Any,
    *,
    allow_multiple: bool,
) -> tuple[list[dict[str, Any]] | None, list[str]]:
    if not isinstance(raw_options, list):
        return None, ["Options must be a list."]
    if not (MIN_MCQ_OPTIONS <= len(raw_options) <= MAX_MCQ_OPTIONS):
        return None, [
            f"Provide between {MIN_MCQ_OPTIONS} and {MAX_MCQ_OPTIONS} options."
        ]

    errors: list[str] = []
    normalized: list[dict[str, Any]] = []
    for index, item in enumerate(raw_options, start=1):
        serializer = MCQOptionInputSerializer(data=item)
        if not serializer.is_valid():
            errors.append(
                f"Option {index}: {_format_serializer_errors(serializer.errors)}"
            )
            continue
        normalized.append(
            {
                "text": serializer.validated_data["text"],
                "is_correct": bool(
                    serializer.validated_data.get("is_correct", False)
                ),
            }
        )
    if errors:
        return None, errors

    correct_count = sum(1 for option in normalized if option["is_correct"])
    if allow_multiple:
        if correct_count < 1:
            return None, ["Select at least one correct answer."]
    elif correct_count != 1:
        return None, ["Single-answer questions must have exactly one correct option."]
    return normalized, []


def _parse_test_cases(
    raw_test_cases: Any,
) -> tuple[list[dict[str, Any]] | None, list[str]]:
    if not isinstance(raw_test_cases, list):
        return None, ["Test cases must be a list."]
    if len(raw_test_cases) > MAX_TEST_CASES:
        return None, [f"A problem can have at most {MAX_TEST_CASES} test cases."]

    errors: list[str] = []
    normalized: list[dict[str, Any]] = []
    for index, item in enumerate(raw_test_cases, start=1):
        serializer = TestCaseInputSerializer(data=item)
        if not serializer.is_valid():
            errors.append(
                f"Test case {index}: {_format_serializer_errors(serializer.errors)}"
            )
            continue
        data = serializer.validated_data
        normalized.append(
            {
                "input": data.get("input", ""),
                "expected_output": data["expected_output"],
                "is_sample": bool(data.get("is_sample", False)),
                "weight": int(data.get("weight", 1)),
            }
        )
    if errors:
        return None, errors
    return normalized, []


class ProblemValidationMixin:
    """Cross-field validation mirroring the problem-bank rules."""

    def _provided_fields(self) -> set[str]:
        initial = getattr(self, "initial_data", None)
        if isinstance(initial, dict):
            return set(initial.keys())
        return set()

    def validate_tags(self, value: Any) -> list[str]:
        if not isinstance(value, list):
            raise serializers.ValidationError("Tags must be a list.")
        if len(value) > MAX_PROBLEM_TAGS:
            raise serializers.ValidationError(
                f"You can add up to {MAX_PROBLEM_TAGS} tags."
            )
        normalized: list[str] = []
        seen: set[str] = set()
        for raw_name in value:
            if not isinstance(raw_name, str):
                raise serializers.ValidationError("Each tag must be a string.")
            name = " ".join(raw_name.split())
            if not name:
                raise serializers.ValidationError("Tag names cannot be blank.")
            if len(name) > MAX_TAG_LENGTH:
                raise serializers.ValidationError(
                    f"Tag names cannot exceed {MAX_TAG_LENGTH} characters."
                )
            key = name.casefold()
            if key in seen:
                continue
            seen.add(key)
            normalized.append(name)
        return normalized

    def validate_allowed_languages(self, value: Any) -> list[str]:
        if not isinstance(value, list):
            raise serializers.ValidationError(
                "Allowed languages must be a list."
            )
        if len(value) > len(LANGUAGE_CODES):
            raise serializers.ValidationError(
                f"At most {len(LANGUAGE_CODES)} allowed languages are permitted."
            )
        normalized: list[str] = []
        seen: set[str] = set()
        for raw_language in value:
            if not isinstance(raw_language, str) or raw_language not in LANGUAGE_CODES:
                raise serializers.ValidationError(
                    "Allowed languages must be chosen from: "
                    + ", ".join(LANGUAGE_CODES)
                    + "."
                )
            if raw_language in seen:
                raise serializers.ValidationError(
                    "Duplicate languages are not allowed."
                )
            seen.add(raw_language)
            normalized.append(raw_language)
        return normalized

    def validate_starter_code(self, value: Any) -> dict[str, str]:
        if not isinstance(value, dict):
            raise serializers.ValidationError(
                "Starter code must be an object mapping languages to code."
            )
        normalized: dict[str, str] = {}
        for language, code in value.items():
            if not isinstance(language, str) or not isinstance(code, str):
                raise serializers.ValidationError(
                    "Starter code keys and values must be strings."
                )
            if len(code) > MAX_STARTER_CODE_LENGTH:
                raise serializers.ValidationError(
                    "Starter code entries cannot exceed "
                    f"{MAX_STARTER_CODE_LENGTH} characters."
                )
            normalized[language] = code
        return normalized

    def validate_image_upload_ids(self, value: Any) -> list[uuid.UUID]:
        if not isinstance(value, list):
            raise serializers.ValidationError(
                "Image upload IDs must be a list."
            )
        if len(value) > MAX_STATEMENT_IMAGES:
            raise serializers.ValidationError(
                f"A problem can have at most {MAX_STATEMENT_IMAGES} statement images."
            )
        normalized: list[uuid.UUID] = []
        seen: set[uuid.UUID] = set()
        for raw_upload_id in value:
            if isinstance(raw_upload_id, uuid.UUID):
                parsed = raw_upload_id
            elif isinstance(raw_upload_id, str):
                try:
                    parsed = uuid.UUID(raw_upload_id)
                except ValueError:
                    raise serializers.ValidationError(
                        "Each upload ID must be a valid UUID."
                    )
            else:
                raise serializers.ValidationError(
                    "Each upload ID must be a valid UUID."
                )
            if parsed in seen:
                raise serializers.ValidationError(
                    "Duplicate upload IDs are not allowed."
                )
            seen.add(parsed)
            normalized.append(parsed)
        return normalized

    def _validate_images(
        self,
        attrs: dict[str, Any],
        errors: dict[str, list[str]],
        provided: set[str],
    ) -> None:
        if "image_upload_ids" not in provided:
            return
        upload_ids = attrs.get("image_upload_ids", [])
        if len(upload_ids) > MAX_STATEMENT_IMAGES:
            errors.setdefault("image_upload_ids", []).append(
                f"A problem can have at most {MAX_STATEMENT_IMAGES} statement images."
            )

    def _validate_type_specific(
        self,
        attrs: dict[str, Any],
        *,
        existing: Problem | None,
        provided: set[str],
    ) -> dict[str, list[str]]:
        errors: dict[str, list[str]] = {}
        problem_type = (
            existing.type if existing is not None else attrs.get("type")
        )

        coding_fields = (
            "constraints",
            "allowed_languages",
            "starter_code",
            "time_limit_ms",
            "memory_limit_mb",
        )
        mcq_fields = ("options", "allow_multiple_answers")

        if problem_type == Problem.Type.CODING:
            for field in mcq_fields:
                if field in provided:
                    errors[field] = ["Only allowed for MCQ problems."]

            allowed_languages = attrs.get(
                "allowed_languages",
                existing.allowed_languages if existing is not None else [],
            )
            if not allowed_languages:
                errors["allowed_languages"] = [
                    "At least one allowed language is required."
                ]
            starter_code = attrs.get(
                "starter_code",
                existing.starter_code if existing is not None else {},
            )
            if isinstance(starter_code, dict):
                invalid_languages = [
                    key for key in starter_code if key not in allowed_languages
                ]
                if invalid_languages:
                    errors["starter_code"] = [
                        "Starter code is only allowed for selected languages."
                    ]

            if "test_cases" in provided:
                normalized, test_case_errors = _parse_test_cases(
                    attrs.get("test_cases")
                )
                if test_case_errors:
                    errors["test_cases"] = test_case_errors
                else:
                    attrs["test_cases"] = normalized
        elif problem_type == Problem.Type.MCQ:
            for field in (*coding_fields, "test_cases"):
                if field in provided:
                    errors[field] = ["Only allowed for coding problems."]

            allow_multiple = bool(
                attrs.get(
                    "allow_multiple_answers",
                    existing.allow_multiple_answers
                    if existing is not None
                    else False,
                )
            )
            if "options" in provided:
                normalized, option_errors = _parse_options(
                    attrs.get("options"),
                    allow_multiple=allow_multiple,
                )
                if option_errors:
                    errors["options"] = option_errors
                else:
                    attrs["options"] = normalized
            elif existing is None:
                errors["options"] = ["Options are required for MCQ problems."]
            else:
                existing_options = [
                    {"text": option.text, "is_correct": option.is_correct}
                    for option in existing.options.all()
                ]
                _, option_errors = _parse_options(
                    existing_options,
                    allow_multiple=allow_multiple,
                )
                if option_errors:
                    errors["options"] = option_errors
        else:
            for field in coding_fields:
                if field in provided:
                    errors[field] = ["Only allowed for coding problems."]
            for field in mcq_fields:
                if field in provided:
                    errors[field] = ["Only allowed for MCQ problems."]
            if "test_cases" in provided:
                errors["test_cases"] = ["Only allowed for coding problems."]

        return errors

    def _validate_problem(
        self,
        attrs: dict[str, Any],
        *,
        existing: Problem | None,
    ) -> dict[str, Any]:
        provided = self._provided_fields()
        errors: dict[str, list[str]] = {}
        if (
            existing is not None
            and "type" in attrs
            and attrs["type"] != existing.type
        ):
            errors["type"] = ["Problem type cannot be changed after creation."]
        errors.update(
            self._validate_type_specific(
                attrs,
                existing=existing,
                provided=provided,
            )
        )
        self._validate_images(attrs, errors, provided)
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class ProblemCreateSerializer(
    ProblemValidationMixin,
    StrictInputSerializerMixin,
    serializers.Serializer,
):
    protected_fields = PROBLEM_PROTECTED_FIELDS

    type = serializers.ChoiceField(choices=Problem.Type.choices)
    title = serializers.CharField(max_length=MAX_TITLE_LENGTH)
    statement = serializers.CharField(
        max_length=MAX_STATEMENT_LENGTH,
        trim_whitespace=False,
    )
    constraints = serializers.CharField(
        max_length=MAX_CONSTRAINTS_LENGTH,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
        default="",
    )
    difficulty = serializers.ChoiceField(
        choices=Problem.Difficulty.choices,
        required=False,
        default=Problem.Difficulty.MEDIUM,
    )
    points = serializers.IntegerField(
        min_value=MIN_POINTS,
        max_value=MAX_POINTS,
    )
    tags = serializers.JSONField(required=False)
    allowed_languages = serializers.JSONField(required=False)
    starter_code = serializers.JSONField(required=False)
    time_limit_ms = serializers.IntegerField(
        min_value=MIN_TIME_LIMIT_MS,
        max_value=MAX_TIME_LIMIT_MS,
        required=False,
        default=DEFAULT_TIME_LIMIT_MS,
    )
    memory_limit_mb = serializers.IntegerField(
        min_value=MIN_MEMORY_LIMIT_MB,
        max_value=MAX_MEMORY_LIMIT_MB,
        required=False,
        default=DEFAULT_MEMORY_LIMIT_MB,
    )
    allow_multiple_answers = serializers.BooleanField(
        required=False,
        default=False,
    )
    options = serializers.JSONField(required=False)
    test_cases = serializers.JSONField(required=False)
    image_upload_ids = serializers.JSONField(required=False)

    def validate_statement(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Statement cannot be blank.")
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        return self._validate_problem(attrs, existing=None)


class ProblemUpdateSerializer(
    ProblemValidationMixin,
    StrictInputSerializerMixin,
    serializers.Serializer,
):
    protected_fields = PROBLEM_PROTECTED_FIELDS

    type = serializers.ChoiceField(
        choices=Problem.Type.choices,
        required=False,
    )
    title = serializers.CharField(
        max_length=MAX_TITLE_LENGTH,
        required=False,
    )
    statement = serializers.CharField(
        max_length=MAX_STATEMENT_LENGTH,
        required=False,
        trim_whitespace=False,
    )
    constraints = serializers.CharField(
        max_length=MAX_CONSTRAINTS_LENGTH,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
    )
    difficulty = serializers.ChoiceField(
        choices=Problem.Difficulty.choices,
        required=False,
    )
    points = serializers.IntegerField(
        min_value=MIN_POINTS,
        max_value=MAX_POINTS,
        required=False,
    )
    tags = serializers.JSONField(required=False)
    allowed_languages = serializers.JSONField(required=False)
    starter_code = serializers.JSONField(required=False)
    time_limit_ms = serializers.IntegerField(
        min_value=MIN_TIME_LIMIT_MS,
        max_value=MAX_TIME_LIMIT_MS,
        required=False,
    )
    memory_limit_mb = serializers.IntegerField(
        min_value=MIN_MEMORY_LIMIT_MB,
        max_value=MAX_MEMORY_LIMIT_MB,
        required=False,
    )
    allow_multiple_answers = serializers.BooleanField(required=False)
    options = serializers.JSONField(required=False)
    test_cases = serializers.JSONField(required=False)
    image_upload_ids = serializers.JSONField(required=False)

    def validate_statement(self, value: str) -> str:
        if not value.strip():
            raise serializers.ValidationError("Statement cannot be blank.")
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        problem: Problem | None = self.context.get("problem")
        if problem is None:
            raise serializers.ValidationError(
                "Problem context is required for updates."
            )
        return self._validate_problem(attrs, existing=problem)


class ProblemListQuerySerializer(serializers.Serializer):
    search = serializers.CharField(
        max_length=200,
        required=False,
        allow_blank=True,
    )
    type = serializers.ChoiceField(
        choices=Problem.Type.choices,
        required=False,
    )
    difficulty = serializers.ChoiceField(
        choices=Problem.Difficulty.choices,
        required=False,
    )
    tag = serializers.UUIDField(required=False)
    sortBy = serializers.ChoiceField(
        choices=LIST_SORT_FIELDS,
        required=False,
        default="createdAt",
    )
    order = serializers.ChoiceField(
        choices=LIST_ORDER_VALUES,
        required=False,
        default="desc",
    )
    page = serializers.IntegerField(min_value=1, required=False, default=1)
    limit = serializers.IntegerField(
        min_value=1,
        max_value=100,
        required=False,
        default=10,
    )

    def validate_search(self, value: str) -> str:
        return value.strip()


class TagSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()


class MCQOptionSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    text = serializers.CharField()
    is_correct = serializers.BooleanField()
    order = serializers.IntegerField()


class TestCaseSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    input = serializers.CharField(allow_blank=True)
    expected_output = serializers.CharField()
    is_sample = serializers.BooleanField()
    weight = serializers.IntegerField()


class StatementImageSerializer(serializers.Serializer):
    url = serializers.URLField()


class ProblemListItemSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    type = serializers.CharField()
    difficulty = serializers.CharField()
    points = serializers.IntegerField()
    tags = TagSerializer(many=True)
    option_count = serializers.IntegerField()
    test_case_count = serializers.IntegerField()
    sample_test_case_count = serializers.IntegerField()
    hidden_test_case_count = serializers.IntegerField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class ProblemDetailSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    type = serializers.CharField()
    statement = serializers.CharField()
    constraints = serializers.CharField(allow_blank=True)
    difficulty = serializers.CharField()
    points = serializers.IntegerField()
    allowed_languages = serializers.ListField(child=serializers.CharField())
    starter_code = serializers.DictField()
    time_limit_ms = serializers.IntegerField()
    memory_limit_mb = serializers.IntegerField()
    allow_multiple_answers = serializers.BooleanField()
    tags = TagSerializer(many=True)
    options = MCQOptionSerializer(many=True)
    test_cases = TestCaseSerializer(many=True)
    images = StatementImageSerializer(many=True)
    option_count = serializers.IntegerField()
    test_case_count = serializers.IntegerField()
    sample_test_case_count = serializers.IntegerField()
    hidden_test_case_count = serializers.IntegerField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


def serialize_option(option: MCQOption) -> dict[str, Any]:
    return {
        "id": option.id,
        "text": option.text,
        "is_correct": option.is_correct,
        "order": option.order,
    }


def serialize_test_case(test_case: TestCase) -> dict[str, Any]:
    return {
        "id": test_case.id,
        "input": test_case.input,
        "expected_output": test_case.expected_output,
        "is_sample": test_case.is_sample,
        "weight": test_case.weight,
    }
