from __future__ import annotations

import pytest
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction

from apps.problems.models import MCQOption, Problem, Tag
from apps.problems.models import TestCase as TestCaseModel

pytestmark = pytest.mark.django_db


def _problem(company, **overrides):
    defaults = {
        "company": company,
        "type": Problem.Type.WRITTEN,
        "title": "Question",
        "statement": "Explain something.",
        "points": 10,
    }
    defaults.update(overrides)
    return Problem.objects.create(**defaults)


class TestProblemModel:
    def test_defaults(self, company):
        problem = _problem(company)
        assert problem.difficulty == Problem.Difficulty.MEDIUM
        assert problem.constraints == ""
        assert problem.allowed_languages == []
        assert problem.starter_code == {}
        assert problem.time_limit_ms == 2000
        assert problem.memory_limit_mb == 256
        assert problem.allow_multiple_answers is False
        assert problem.statement_images == []
        assert problem.deleted_at is None
        assert problem.is_deleted is False

    def test_points_must_be_positive_at_database(self, company):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                _problem(company, points=0)

    def test_points_must_be_positive_in_validation(self, company):
        problem = Problem(
            company=company,
            type=Problem.Type.WRITTEN,
            title="Invalid",
            statement="Invalid.",
            points=0,
        )
        with pytest.raises(DjangoValidationError):
            problem.full_clean()

    def test_soft_delete_hides_from_default_manager(self, company):
        problem = _problem(company)
        problem.delete()
        assert Problem.objects.filter(pk=problem.pk).exists() is False
        assert Problem.all_objects.get(pk=problem.pk).is_deleted is True
        deleted = Problem.all_objects.get(pk=problem.pk)
        assert deleted.deleted_at is not None
        deleted.restore()
        assert Problem.objects.filter(pk=problem.pk).exists() is True

    def test_soft_delete_queryset_marks_deleted(self, company):
        _problem(company, title="One")
        _problem(company, title="Two")
        Problem.objects.all().delete()
        assert Problem.objects.count() == 0
        assert Problem.all_objects.count() == 2
        assert Problem.all_objects.filter(deleted_at__isnull=False).count() == 2


class TestTagModel:
    def test_case_insensitive_uniqueness(self):
        Tag.objects.create(name="Arrays")
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Tag.objects.create(name="arrays")
        assert Tag.objects.count() == 1

    def test_default_ordering_by_name(self):
        Tag.objects.create(name="zeta")
        Tag.objects.create(name="Alpha")
        Tag.objects.create(name="beta")
        assert [tag.name for tag in Tag.objects.all()] == ["Alpha", "beta", "zeta"]


class TestMCQOptionModel:
    def test_order_is_unique_per_problem(self, company):
        problem = _problem(company, type=Problem.Type.MCQ)
        MCQOption.objects.create(problem=problem, text="A", order=0)
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                MCQOption.objects.create(problem=problem, text="B", order=0)

    def test_order_nonnegative_constraint(self, company):
        problem = _problem(company, type=Problem.Type.MCQ)
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                MCQOption.objects.create(problem=problem, text="A", order=-1)

    def test_deleted_with_problem_hard_delete_cascades(self, company):
        problem = _problem(company, type=Problem.Type.MCQ)
        MCQOption.objects.create(problem=problem, text="A", order=0)
        problem.hard_delete()
        assert MCQOption.objects.count() == 0


class TestTestCaseModel:
    def test_weight_must_be_positive(self, company):
        problem = _problem(company, type=Problem.Type.CODING)
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                TestCaseModel.objects.create(
                    problem=problem,
                    expected_output="out",
                    weight=0,
                )
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                TestCaseModel.objects.create(
                    problem=problem,
                    expected_output="out",
                    weight=-1,
                )

    def test_defaults(self, company):
        problem = _problem(company, type=Problem.Type.CODING)
        case = TestCaseModel.objects.create(problem=problem, expected_output="out")
        assert case.input == ""
        assert case.is_sample is False
        assert case.weight == 1
