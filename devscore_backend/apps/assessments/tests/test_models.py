from __future__ import annotations

import uuid

import pytest
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from apps.assessments.models import Assessment, AssessmentQuestion

pytestmark = pytest.mark.django_db


def _assessment(company, **overrides):
    defaults = {
        "company": company,
        "title": "Backend Screening",
    }
    defaults.update(overrides)
    return Assessment.objects.create(**defaults)


class TestAssessmentModel:
    def test_defaults(self, company):
        assessment = _assessment(company)
        assert assessment.status == Assessment.Status.DRAFT
        assert assessment.duration_minutes == 60
        assert assessment.pass_mark == 0
        assert assessment.instructions == ""
        assert assessment.shuffle_questions is False
        assert assessment.shuffle_options is False
        assert assessment.deleted_at is None

    def test_duration_must_be_positive(self, company):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                _assessment(company, duration_minutes=0)

    def test_pass_mark_must_be_nonnegative(self, company):
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                _assessment(company, pass_mark=-1)

    def test_soft_delete_managers(self, company):
        assessment = _assessment(company)
        assessment.delete()
        assert Assessment.objects.filter(pk=assessment.pk).exists() is False
        assert Assessment.all_objects.filter(pk=assessment.pk).exists() is True
        assert Assessment.all_objects.get(pk=assessment.pk).deleted_at is not None


class TestAssessmentQuestionModel:
    def test_question_points_must_be_positive(self, company, written_problem):
        assessment = _assessment(company)
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                AssessmentQuestion.objects.create(
                    assessment=assessment,
                    problem=written_problem,
                    order=0,
                    points=0,
                )

    def test_unique_order_per_assessment(self, company, written_problem, coding_problem):
        assessment = _assessment(company)
        AssessmentQuestion.objects.create(
            assessment=assessment,
            problem=written_problem,
            order=0,
            points=10,
        )
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                AssessmentQuestion.objects.create(
                    assessment=assessment,
                    problem=coding_problem,
                    order=0,
                    points=10,
                )

    def test_ordering_and_snapshot_persistence(
        self, company, written_problem, coding_problem
    ):
        assessment = _assessment(company)
        second = AssessmentQuestion.objects.create(
            assessment=assessment,
            problem=written_problem,
            order=1,
            points=20,
            snapshot={"title": "Snapshot"},
        )
        first = AssessmentQuestion.objects.create(
            assessment=assessment,
            problem=coding_problem,
            order=0,
            points=10,
        )
        ordered = list(assessment.questions.all())
        assert ordered == [first, second]
        second.refresh_from_db()
        assert second.snapshot == {"title": "Snapshot"}

    def test_problem_hard_delete_is_protected_but_soft_delete_allowed(
        self, company, written_problem
    ):
        assessment = _assessment(company)
        AssessmentQuestion.objects.create(
            assessment=assessment,
            problem=written_problem,
            order=0,
            points=10,
        )
        with pytest.raises(ProtectedError):
            written_problem.hard_delete()
        written_problem.delete()
        written_problem.refresh_from_db()
        assert written_problem.deleted_at is not None

    def test_question_ids_are_uuids(self, company, written_problem):
        assessment = _assessment(company)
        question = AssessmentQuestion.objects.create(
            assessment=assessment,
            problem=written_problem,
            order=0,
            points=10,
        )
        assert isinstance(question.id, uuid.UUID)
