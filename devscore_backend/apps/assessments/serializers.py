"""Strict input validation and output serializers for assessments."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from apps.core.serializers import StrictInputSerializerMixin
from apps.problems.serializers import TagSerializer

MAX_TITLE_LENGTH = 200
MAX_INSTRUCTIONS_LENGTH = 10000
MIN_DURATION_MINUTES = 1
MAX_DURATION_MINUTES = 1440
DEFAULT_DURATION_MINUTES = 60
MIN_PASS_MARK = 0
MAX_PASS_MARK = 1_000_000
DEFAULT_PASS_MARK = 0
MIN_QUESTION_POINTS = 1
MAX_QUESTION_POINTS = 1000
MAX_QUESTIONS = 100

ASSESSMENT_STATUS_VALUES = ("draft", "published", "closed", "archived")
LIST_SORT_FIELDS = ("createdAt", "updatedAt", "title", "durationMinutes", "passMark")
LIST_ORDER_VALUES = ("asc", "desc")

ASSESSMENT_PROTECTED_FIELDS = (
    "id",
    "company",
    "status",
    "published_at",
    "closed_at",
    "archived_at",
    "deleted_at",
    "created_at",
    "updated_at",
    "question_count",
    "total_points",
    "questions",
)

QUESTION_PROTECTED_FIELDS = (
    "id",
    "assessment",
    "order",
    "snapshot",
    "source",
    "problem",
    "created_at",
    "updated_at",
)

QUESTION_ITEM_PROTECTED_FIELDS = (
    "id",
    "assessment",
    "order",
    "snapshot",
    "source",
    "problem",
    "created_at",
    "updated_at",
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


def _format_errors(errors: Any) -> str:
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


class AssessmentCreateSerializer(
    StrictInputSerializerMixin,
    serializers.Serializer,
):
    protected_fields = ASSESSMENT_PROTECTED_FIELDS

    title = serializers.CharField(max_length=MAX_TITLE_LENGTH)
    instructions = serializers.CharField(
        max_length=MAX_INSTRUCTIONS_LENGTH,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
        default="",
    )
    duration_minutes = serializers.IntegerField(
        min_value=MIN_DURATION_MINUTES,
        max_value=MAX_DURATION_MINUTES,
        required=False,
        default=DEFAULT_DURATION_MINUTES,
    )
    pass_mark = serializers.IntegerField(
        min_value=MIN_PASS_MARK,
        max_value=MAX_PASS_MARK,
        required=False,
        default=DEFAULT_PASS_MARK,
    )
    shuffle_questions = serializers.BooleanField(required=False, default=False)
    shuffle_options = serializers.BooleanField(required=False, default=False)


class AssessmentUpdateSerializer(
    StrictInputSerializerMixin,
    serializers.Serializer,
):
    protected_fields = ASSESSMENT_PROTECTED_FIELDS

    title = serializers.CharField(
        max_length=MAX_TITLE_LENGTH,
        required=False,
    )
    instructions = serializers.CharField(
        max_length=MAX_INSTRUCTIONS_LENGTH,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
    )
    duration_minutes = serializers.IntegerField(
        min_value=MIN_DURATION_MINUTES,
        max_value=MAX_DURATION_MINUTES,
        required=False,
    )
    pass_mark = serializers.IntegerField(
        min_value=MIN_PASS_MARK,
        max_value=MAX_PASS_MARK,
        required=False,
    )
    shuffle_questions = serializers.BooleanField(required=False)
    shuffle_options = serializers.BooleanField(required=False)


class AssessmentQuestionItemSerializer(
    StrictInputSerializerMixin,
    serializers.Serializer,
):
    protected_fields = QUESTION_ITEM_PROTECTED_FIELDS

    problem_id = serializers.UUIDField()
    points = serializers.IntegerField(
        min_value=MIN_QUESTION_POINTS,
        max_value=MAX_QUESTION_POINTS,
        required=False,
    )


class AssessmentQuestionsPutSerializer(serializers.Serializer):
    questions = serializers.JSONField()

    def validate_questions(self, value: Any) -> list[dict[str, Any]]:
        if not isinstance(value, list):
            raise serializers.ValidationError("Questions must be a list.")
        if len(value) > MAX_QUESTIONS:
            raise serializers.ValidationError(
                f"An assessment can include at most {MAX_QUESTIONS} questions."
            )

        errors: list[str] = []
        normalized: list[dict[str, Any]] = []
        seen: set[Any] = set()
        for index, item in enumerate(value, start=1):
            if not isinstance(item, dict):
                errors.append(f"Question {index}: Expected an object.")
                continue
            serializer = AssessmentQuestionItemSerializer(data=item)
            if not serializer.is_valid():
                errors.append(
                    f"Question {index}: {_format_errors(serializer.errors)}"
                )
                continue
            problem_id = serializer.validated_data["problem_id"]
            if problem_id in seen:
                errors.append(
                    f"Question {index}: This problem is already included in the assessment."
                )
                continue
            seen.add(problem_id)
            normalized.append(
                {
                    "problem_id": problem_id,
                    "points": serializer.validated_data.get("points"),
                }
            )
        if errors:
            raise serializers.ValidationError(errors)
        return normalized


class AssessmentListQuerySerializer(serializers.Serializer):
    search = serializers.CharField(
        max_length=200,
        required=False,
        allow_blank=True,
    )
    status = serializers.ChoiceField(
        choices=ASSESSMENT_STATUS_VALUES,
        required=False,
    )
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


class AssessmentOptionSerializer(serializers.Serializer):
    id = serializers.CharField()
    text = serializers.CharField()
    is_correct = serializers.BooleanField()
    order = serializers.IntegerField()


class AssessmentTestCaseSerializer(serializers.Serializer):
    input = serializers.CharField(allow_blank=True)
    expected_output = serializers.CharField()
    is_sample = serializers.BooleanField()
    weight = serializers.IntegerField()


class AssessmentImageSerializer(serializers.Serializer):
    url = serializers.URLField()


class AssessmentProblemContentSerializer(serializers.Serializer):
    id = serializers.CharField()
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
    options = AssessmentOptionSerializer(many=True)
    test_cases = AssessmentTestCaseSerializer(many=True)
    images = AssessmentImageSerializer(many=True)
    option_count = serializers.IntegerField()
    test_case_count = serializers.IntegerField()
    sample_test_case_count = serializers.IntegerField()
    hidden_test_case_count = serializers.IntegerField()


class AssessmentQuestionSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    problem_id = serializers.UUIDField()
    order = serializers.IntegerField()
    points = serializers.IntegerField()
    source = serializers.ChoiceField(choices=("live", "snapshot"))
    problem = AssessmentProblemContentSerializer()


class AssessmentListItemSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    status = serializers.CharField()
    duration_minutes = serializers.IntegerField()
    pass_mark = serializers.IntegerField()
    shuffle_questions = serializers.BooleanField()
    shuffle_options = serializers.BooleanField()
    question_count = serializers.IntegerField()
    total_points = serializers.IntegerField()
    published_at = serializers.DateTimeField(allow_null=True)
    closed_at = serializers.DateTimeField(allow_null=True)
    archived_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class AssessmentDetailSerializer(AssessmentListItemSerializer):
    instructions = serializers.CharField(allow_blank=True)
    questions = AssessmentQuestionSerializer(many=True)
