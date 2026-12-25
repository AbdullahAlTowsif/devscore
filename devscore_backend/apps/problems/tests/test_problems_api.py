from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import User
from apps.companies.models import Company
from apps.problems.models import MCQOption, Problem, Tag
from apps.problems.models import TestCase as TestCaseModel

from .conftest import (
    coding_payload,
    error_fields,
    mcq_payload,
    written_payload,
)

pytestmark = pytest.mark.django_db

LIST_ITEM_KEYS = {
    "id",
    "title",
    "type",
    "difficulty",
    "points",
    "tags",
    "option_count",
    "test_case_count",
    "sample_test_case_count",
    "hidden_test_case_count",
    "created_at",
    "updated_at",
}

DETAIL_KEYS = {
    "id",
    "title",
    "type",
    "statement",
    "constraints",
    "difficulty",
    "points",
    "allowed_languages",
    "starter_code",
    "time_limit_ms",
    "memory_limit_mb",
    "allow_multiple_answers",
    "tags",
    "options",
    "test_cases",
    "images",
    "option_count",
    "test_case_count",
    "sample_test_case_count",
    "hidden_test_case_count",
    "created_at",
    "updated_at",
}


def _create(api_client, user, payload):
    api_client.force_authenticate(user)
    response = api_client.post("/api/v1/problems", payload, format="json")
    assert response.status_code == 201, response.json()
    return response.json()["data"]


def _orm_problem(company, **overrides):
    defaults = {
        "company": company,
        "type": Problem.Type.WRITTEN,
        "title": "Question",
        "statement": "Explain.",
        "points": 10,
    }
    defaults.update(overrides)
    return Problem.objects.create(**defaults)


class TestProblemPermissions:
    def test_unauthenticated_is_401(self, api_client, company):
        problem = _orm_problem(company)
        requests = [
            ("get", "/api/v1/problems"),
            ("post", "/api/v1/problems"),
            ("get", f"/api/v1/problems/{problem.id}"),
            ("patch", f"/api/v1/problems/{problem.id}"),
            ("delete", f"/api/v1/problems/{problem.id}"),
            ("post", f"/api/v1/problems/{problem.id}/test-cases"),
            ("get", "/api/v1/tags"),
        ]
        for method, url in requests:
            response = getattr(api_client, method)(
                url, {}, format="json"
            ) if method in {"post", "patch"} else getattr(api_client, method)(url)
            assert response.status_code == 401, (method, url)
            assert response.json()["success"] is False

    def test_candidate_and_admin_are_403(
        self, api_client, candidate, admin, recruiter, company
    ):
        problem = _orm_problem(company)
        case = TestCaseModel.objects.create(problem=problem, expected_output="x")
        for user in (candidate, admin):
            api_client.force_authenticate(user)
            assert api_client.get("/api/v1/problems").status_code == 403
            assert api_client.get("/api/v1/tags").status_code == 403
            assert api_client.get(f"/api/v1/problems/{problem.id}").status_code == 403
            assert api_client.post(
                "/api/v1/problems", coding_payload(), format="json"
            ).status_code == 403
            assert api_client.patch(
                f"/api/v1/problems/{problem.id}", {"title": "No"}, format="json"
            ).status_code == 403
            assert api_client.delete(f"/api/v1/problems/{problem.id}").status_code == 403
            assert api_client.post(
                f"/api/v1/problems/{problem.id}/test-cases",
                {"expected_output": "x"},
                format="json",
            ).status_code == 403
            assert api_client.patch(
                f"/api/v1/problems/{problem.id}/test-cases/{case.id}",
                {"weight": 2},
                format="json",
            ).status_code == 403
            assert api_client.delete(
                f"/api/v1/problems/{problem.id}/test-cases/{case.id}"
            ).status_code == 403

    def test_demo_recruiter_can_read_but_not_mutate(
        self, api_client, demo_recruiter
    ):
        demo_company = Company.objects.create(
            owner=demo_recruiter, name="Demo Co"
        )
        problem = _orm_problem(demo_company)
        case = TestCaseModel.objects.create(problem=problem, expected_output="x")
        api_client.force_authenticate(demo_recruiter)

        listing = api_client.get("/api/v1/problems")
        assert listing.status_code == 200
        assert listing.json()["data"]["meta"]["total"] == 1
        assert api_client.get("/api/v1/tags").status_code == 200
        detail = api_client.get(f"/api/v1/problems/{problem.id}")
        assert detail.status_code == 200
        assert detail.json()["data"]["id"] == str(problem.id)

        mutations = [
            api_client.post("/api/v1/problems", written_payload(), format="json"),
            api_client.patch(
                f"/api/v1/problems/{problem.id}", {"title": "No"}, format="json"
            ),
            api_client.delete(f"/api/v1/problems/{problem.id}"),
            api_client.post(
                f"/api/v1/problems/{problem.id}/test-cases",
                {"expected_output": "x"},
                format="json",
            ),
            api_client.patch(
                f"/api/v1/problems/{problem.id}/test-cases/{case.id}",
                {"weight": 2},
                format="json",
            ),
            api_client.delete(
                f"/api/v1/problems/{problem.id}/test-cases/{case.id}"
            ),
        ]
        for response in mutations:
            assert response.status_code == 403
            assert response.json()["success"] is False
        assert Problem.objects.filter(company=demo_company).count() == 1
        assert not Problem.objects.filter(title="Design a Rate Limiter").exists()

    def test_suspended_company_is_403_for_mutations_only(
        self, api_client, recruiter, company
    ):
        problem = _create(api_client, recruiter, coding_payload())
        case = TestCaseModel.objects.filter(problem_id=problem["id"]).first()
        assert case is not None
        company.status = Company.Status.SUSPENDED
        company.save(update_fields=["status"])

        assert api_client.get("/api/v1/problems").status_code == 200
        assert api_client.get("/api/v1/tags").status_code == 200
        assert api_client.get(f"/api/v1/problems/{problem['id']}").status_code == 200

        mutations = [
            api_client.post("/api/v1/problems", coding_payload(), format="json"),
            api_client.patch(
                f"/api/v1/problems/{problem['id']}",
                {"title": "Changed"},
                format="json",
            ),
            api_client.delete(f"/api/v1/problems/{problem['id']}"),
            api_client.post(
                f"/api/v1/problems/{problem['id']}/test-cases",
                {"expected_output": "y"},
                format="json",
            ),
            api_client.patch(
                f"/api/v1/problems/{problem['id']}/test-cases/{case.id}",
                {"weight": 3},
                format="json",
            ),
            api_client.delete(
                f"/api/v1/problems/{problem['id']}/test-cases/{case.id}"
            ),
        ]
        for response in mutations:
            assert response.status_code == 403
            assert response.json()["success"] is False
        assert Problem.objects.filter(company=company).count() == 1
        Problem.objects.get(pk=problem["id"])
        assert TestCaseModel.objects.filter(pk=case.id).exists()

    def test_company_isolation_returns_404(
        self, api_client, recruiter, other_recruiter, company
    ):
        other_problem = _create(
            api_client,
            other_recruiter,
            coding_payload(title="Other company problem"),
        )
        case = TestCaseModel.objects.filter(
            problem_id=other_problem["id"]
        ).first()
        assert case is not None

        api_client.force_authenticate(recruiter)
        listing = api_client.get("/api/v1/problems")
        assert listing.json()["data"]["meta"]["total"] == 0
        assert listing.json()["data"]["items"] == []

        assert api_client.get(
            f"/api/v1/problems/{other_problem['id']}"
        ).status_code == 404
        assert api_client.patch(
            f"/api/v1/problems/{other_problem['id']}",
            {"title": "Hijack"},
            format="json",
        ).status_code == 404
        assert api_client.delete(
            f"/api/v1/problems/{other_problem['id']}"
        ).status_code == 404
        assert api_client.post(
            f"/api/v1/problems/{other_problem['id']}/test-cases",
            {"expected_output": "x"},
            format="json",
        ).status_code == 404
        assert api_client.patch(
            f"/api/v1/problems/{other_problem['id']}/test-cases/{case.id}",
            {"weight": 2},
            format="json",
        ).status_code == 404
        assert api_client.delete(
            f"/api/v1/problems/{other_problem['id']}/test-cases/{case.id}"
        ).status_code == 404
        assert Problem.objects.get(pk=other_problem["id"]).title == "Other company problem"

    def test_mismatched_problem_and_test_case_returns_404(
        self, api_client, recruiter, company
    ):
        first = _create(api_client, recruiter, coding_payload(title="First"))
        second = _create(api_client, recruiter, coding_payload(title="Second"))
        case_one = TestCaseModel.objects.filter(problem_id=first["id"]).first()
        assert case_one is not None
        assert api_client.patch(
            f"/api/v1/problems/{second['id']}/test-cases/{case_one.id}",
            {"weight": 2},
            format="json",
        ).status_code == 404
        assert api_client.delete(
            f"/api/v1/problems/{second['id']}/test-cases/{case_one.id}"
        ).status_code == 404
        assert TestCaseModel.objects.filter(pk=case_one.id).exists()


class TestProblemCreate:
    def test_create_coding_problem_with_inline_test_cases(
        self, api_client, recruiter, company
    ):
        api_client.force_authenticate(recruiter)
        response = api_client.post(
            "/api/v1/problems", coding_payload(), format="json"
        )
        assert response.status_code == 201, response.json()
        assert response["Cache-Control"] == "no-store"
        body = response.json()
        assert body["success"] is True
        assert body["message"] == "Problem created."
        data = body["data"]
        assert set(data) == DETAIL_KEYS
        assert data["type"] == "coding"
        assert data["title"] == "Two Sum"
        assert data["difficulty"] == "easy"
        assert data["points"] == 100
        assert data["allowed_languages"] == ["python", "javascript"]
        assert data["starter_code"]["python"].startswith("def two_sum")
        assert data["time_limit_ms"] == 2000
        assert data["memory_limit_mb"] == 256
        assert data["allow_multiple_answers"] is False
        assert data["options"] == []
        assert data["images"] == []
        assert data["option_count"] == 0
        assert data["test_case_count"] == 2
        assert data["sample_test_case_count"] == 1
        assert data["hidden_test_case_count"] == 1
        assert {tag["name"] for tag in data["tags"]} == {"Arrays", "hash-table"}
        by_input = {case["input"]: case for case in data["test_cases"]}
        sample = by_input["[2,7,11,15]\n9"]
        hidden = by_input["[3,3]\n6"]
        assert sample["expected_output"] == "[0,1]"
        assert sample["is_sample"] is True
        assert sample["weight"] == 1
        assert hidden["is_sample"] is False
        assert hidden["weight"] == 2
        assert all(set(case) == {
            "id",
            "input",
            "expected_output",
            "is_sample",
            "weight",
        } for case in data["test_cases"])

        problem = Problem.objects.get(pk=data["id"])
        assert problem.company == company
        assert problem.statement_images == []
        assert TestCaseModel.objects.filter(problem=problem).count() == 2

    def test_coding_minimal_payload_uses_defaults(self, api_client, recruiter):
        payload = {
            "type": "coding",
            "title": "Minimal",
            "statement": "Solve it.",
            "points": 1,
            "allowed_languages": ["python"],
        }
        data = _create(api_client, recruiter, payload)
        assert data["difficulty"] == "medium"
        assert data["constraints"] == ""
        assert data["starter_code"] == {}
        assert data["time_limit_ms"] == 2000
        assert data["memory_limit_mb"] == 256
        assert data["tags"] == []
        assert data["test_cases"] == []
        assert data["test_case_count"] == 0

    def test_create_mcq_single_and_multiple_answer(self, api_client, recruiter):
        single = _create(api_client, recruiter, mcq_payload())
        assert set(single) == DETAIL_KEYS
        assert single["type"] == "mcq"
        assert single["allow_multiple_answers"] is False
        assert single["option_count"] == 2
        assert single["test_cases"] == []
        assert single["allowed_languages"] == []
        assert single["starter_code"] == {}
        options = sorted(single["options"], key=lambda option: option["order"])
        assert [option["text"] for option in options] == ["404 Not Found", "200 OK"]
        assert [option["is_correct"] for option in options] == [True, False]
        assert all(set(option) == {"id", "text", "is_correct", "order"} for option in options)

        multiple = _create(
            api_client,
            recruiter,
            mcq_payload(
                title="Multiple",
                allow_multiple_answers=True,
                options=[
                    {"text": "A", "is_correct": True},
                    {"text": "B", "is_correct": True},
                    {"text": "C", "is_correct": False},
                ],
            ),
        )
        assert multiple["allow_multiple_answers"] is True
        assert sum(1 for option in multiple["options"] if option["is_correct"]) == 2
        assert multiple["option_count"] == 3

    def test_create_written_problem(self, api_client, recruiter):
        data = _create(api_client, recruiter, written_payload())
        assert set(data) == DETAIL_KEYS
        assert data["type"] == "written"
        assert data["difficulty"] == "hard"
        assert data["points"] == 300
        assert data["options"] == []
        assert data["test_cases"] == []
        assert data["allowed_languages"] == []
        assert data["starter_code"] == {}
        assert data["allow_multiple_answers"] is False
        assert data["constraints"] == ""
        assert [(tag["name"]) for tag in data["tags"]] == ["system-design"]

    @pytest.mark.parametrize(
        "overrides, field",
        [
            ({"title": ""}, "title"),
            ({"title": "   "}, "title"),
            ({"title": "x" * 201}, "title"),
            ({"statement": ""}, "statement"),
            ({"statement": "   "}, "statement"),
            ({"statement": "x" * 10001}, "statement"),
            ({"constraints": "x" * 5001}, "constraints"),
            ({"points": 0}, "points"),
            ({"points": 1001}, "points"),
            ({"difficulty": "expert"}, "difficulty"),
            ({"type": "essay"}, "type"),
            ({"allowed_languages": []}, "allowed_languages"),
            ({"allowed_languages": ["ruby"]}, "allowed_languages"),
            ({"allowed_languages": ["python", "python"]}, "allowed_languages"),
            ({"starter_code": {"java": "class A{}"}}, "starter_code"),
            ({"time_limit_ms": 99}, "time_limit_ms"),
            ({"time_limit_ms": 10001}, "time_limit_ms"),
            ({"memory_limit_mb": 15}, "memory_limit_mb"),
            ({"memory_limit_mb": 513}, "memory_limit_mb"),
            ({"options": [{"text": "A", "is_correct": True}]}, "options"),
            ({"allow_multiple_answers": True}, "allow_multiple_answers"),
            ({"tags": ["x" * 51]}, "tags"),
            ({"tags": [" "]}, "tags"),
            ({"tags": [f"tag-{i}" for i in range(21)]}, "tags"),
            ({"unknown": "value"}, "unknown"),
        ],
    )
    def test_invalid_coding_payload_is_rejected(
        self, api_client, recruiter, overrides, field
    ):
        payload = coding_payload(**overrides)
        response = self._post(api_client, recruiter, payload)
        assert response.status_code == 400, response.json()
        assert field in error_fields(response)
        assert Problem.objects.count() == 0

    def _post(self, api_client, recruiter, payload):
        api_client.force_authenticate(recruiter)
        return api_client.post("/api/v1/problems", payload, format="json")

    @pytest.mark.parametrize(
        "test_cases",
        [
            [{"expected_output": ""}],
            [{"expected_output": "   "}],
            [{"input": "x"}],
            [{"expected_output": "x" * 5001}],
            [{"input": "x" * 5001, "expected_output": "x"}],
            [{"expected_output": "x", "weight": 0}],
            [{"expected_output": "x", "weight": 101}],
            [{"expected_output": "x", "unknown": 1}],
            [{"expected_output": "x", "is_correct": True}],
            [{"expected_output": "x"}] * 51,
            "not-a-list",
            ["not-an-object"],
        ],
    )
    def test_invalid_coding_test_cases_are_rejected(
        self, api_client, recruiter, test_cases
    ):
        payload = coding_payload(test_cases=test_cases)
        response = self._post(api_client, recruiter, payload)
        assert response.status_code == 400, response.json()
        assert "test_cases" in error_fields(response)
        assert Problem.objects.count() == 0

    @pytest.mark.parametrize(
        "overrides, field",
        [
            ({"options": []}, "options"),
            ({"options": [{"text": "Only", "is_correct": True}]}, "options"),
            (
                {
                    "options": [
                        {"text": f"Option {i}", "is_correct": False}
                        for i in range(11)
                    ]
                },
                "options",
            ),
            (
                {
                    "options": [
                        {"text": "A", "is_correct": False},
                        {"text": "B", "is_correct": False},
                    ]
                },
                "options",
            ),
            (
                {
                    "allow_multiple_answers": False,
                    "options": [
                        {"text": "A", "is_correct": True},
                        {"text": "B", "is_correct": True},
                    ],
                },
                "options",
            ),
            (
                {
                    "allow_multiple_answers": True,
                    "options": [
                        {"text": "A", "is_correct": False},
                        {"text": "B", "is_correct": False},
                    ],
                },
                "options",
            ),
            (
                {
                    "options": [
                        {"text": "", "is_correct": True},
                        {"text": "B", "is_correct": False},
                    ]
                },
                "options",
            ),
            (
                {
                    "options": [
                        {"text": "x" * 1001, "is_correct": True},
                        {"text": "B", "is_correct": False},
                    ]
                },
                "options",
            ),
            (
                {
                    "options": [
                        {"text": "A", "is_correct": True, "order": 3},
                        {"text": "B", "is_correct": False},
                    ]
                },
                "options",
            ),
            ({"options": "not-a-list"}, "options"),
            ({"constraints": "x"}, "constraints"),
            ({"allowed_languages": ["python"]}, "allowed_languages"),
            ({"starter_code": {"python": "x"}}, "starter_code"),
            ({"time_limit_ms": 2000}, "time_limit_ms"),
            ({"memory_limit_mb": 256}, "memory_limit_mb"),
            ({"test_cases": [{"expected_output": "x"}]}, "test_cases"),
            ({"title": ""}, "title"),
            ({"points": 0}, "points"),
            ({"tags": [f"tag-{i}" for i in range(21)]}, "tags"),
        ],
    )
    def test_invalid_mcq_payload_is_rejected(
        self, api_client, recruiter, overrides, field
    ):
        response = self._post(api_client, recruiter, mcq_payload(**overrides))
        assert response.status_code == 400, response.json()
        assert field in error_fields(response)
        assert Problem.objects.count() == 0

    @pytest.mark.parametrize(
        "overrides, field",
        [
            ({"constraints": "x"}, "constraints"),
            ({"allowed_languages": ["python"]}, "allowed_languages"),
            ({"starter_code": {"python": "x"}}, "starter_code"),
            ({"time_limit_ms": 2000}, "time_limit_ms"),
            ({"memory_limit_mb": 256}, "memory_limit_mb"),
            ({"allow_multiple_answers": True}, "allow_multiple_answers"),
            ({"options": [{"text": "A", "is_correct": True}]}, "options"),
            ({"test_cases": [{"expected_output": "x"}]}, "test_cases"),
            ({"title": ""}, "title"),
            ({"statement": ""}, "statement"),
            ({"points": 1001}, "points"),
        ],
    )
    def test_invalid_written_payload_is_rejected(
        self, api_client, recruiter, overrides, field
    ):
        response = self._post(api_client, recruiter, written_payload(**overrides))
        assert response.status_code == 400, response.json()
        assert field in error_fields(response)
        assert Problem.objects.count() == 0

    @pytest.mark.parametrize(
        "field",
        [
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
        ],
    )
    def test_protected_fields_are_rejected(self, api_client, recruiter, field):
        response = self._post(
            api_client, recruiter, coding_payload(**{field: "client-value"})
        )
        assert response.status_code == 400
        assert field in error_fields(response)
        assert Problem.objects.count() == 0

    def test_unknown_field_is_rejected(self, api_client, recruiter):
        response = self._post(
            api_client, recruiter, coding_payload(unexpected="value")
        )
        assert response.status_code == 400
        assert "unexpected" in error_fields(response)


class TestProblemUpdate:
    def test_patch_updates_common_fields_and_tags(self, api_client, recruiter):
        problem = _create(api_client, recruiter, coding_payload())
        response = api_client.patch(
            f"/api/v1/problems/{problem['id']}",
            {
                "title": "Updated Title",
                "statement": "Updated statement.",
                "difficulty": "hard",
                "points": 250,
                "tags": ["graphs", "Arrays"],
            },
            format="json",
        )
        assert response.status_code == 200, response.json()
        assert response["Cache-Control"] == "no-store"
        data = response.json()["data"]
        assert data["title"] == "Updated Title"
        assert data["statement"] == "Updated statement."
        assert data["difficulty"] == "hard"
        assert data["points"] == 250
        assert {tag["name"] for tag in data["tags"]} == {"Arrays", "graphs"}
        assert data["constraints"] == "- 2 <= nums.length <= 10^4"
        assert data["allowed_languages"] == ["python", "javascript"]
        assert data["test_case_count"] == 2
        stored = Problem.objects.get(pk=problem["id"])
        assert stored.title == "Updated Title"
        assert stored.points == 250

    def test_patch_coding_languages_must_cover_starter_code(
        self, api_client, recruiter
    ):
        problem = _create(api_client, recruiter, coding_payload())
        response = api_client.patch(
            f"/api/v1/problems/{problem['id']}",
            {"allowed_languages": ["python"]},
            format="json",
        )
        assert response.status_code == 400
        assert "starter_code" in error_fields(response)

        response = api_client.patch(
            f"/api/v1/problems/{problem['id']}",
            {
                "allowed_languages": ["python"],
                "starter_code": {"python": "def solve():\n    pass\n"},
            },
            format="json",
        )
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["allowed_languages"] == ["python"]
        assert data["starter_code"] == {"python": "def solve():\n    pass\n"}

    def test_patch_coding_test_cases_replaces_atomically(
        self, api_client, recruiter
    ):
        problem = _create(api_client, recruiter, coding_payload())
        old_ids = {case["id"] for case in problem["test_cases"]}
        response = api_client.patch(
            f"/api/v1/problems/{problem['id']}",
            {
                "test_cases": [
                    {
                        "input": "new-input",
                        "expected_output": "new-output",
                        "is_sample": True,
                        "weight": 4,
                    }
                ]
            },
            format="json",
        )
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["test_case_count"] == 1
        assert data["sample_test_case_count"] == 1
        assert data["hidden_test_case_count"] == 0
        assert len(data["test_cases"]) == 1
        assert data["test_cases"][0]["input"] == "new-input"
        assert data["test_cases"][0]["weight"] == 4
        assert data["test_cases"][0]["id"] not in old_ids
        assert TestCaseModel.objects.filter(problem_id=problem["id"]).count() == 1

        failed = api_client.patch(
            f"/api/v1/problems/{problem['id']}",
            {"test_cases": [{"expected_output": ""}]},
            format="json",
        )
        assert failed.status_code == 400
        assert "test_cases" in error_fields(failed)
        assert TestCaseModel.objects.filter(problem_id=problem["id"]).count() == 1

    def test_patch_mcq_replaces_options_atomically(self, api_client, recruiter):
        problem = _create(api_client, recruiter, mcq_payload())
        old_ids = {option["id"] for option in problem["options"]}
        response = api_client.patch(
            f"/api/v1/problems/{problem['id']}",
            {
                "options": [
                    {"text": "First", "is_correct": False},
                    {"text": "Second", "is_correct": True},
                    {"text": "Third", "is_correct": False},
                ]
            },
            format="json",
        )
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["option_count"] == 3
        assert [option["text"] for option in data["options"]] == [
            "First",
            "Second",
            "Third",
        ]
        assert [option["order"] for option in data["options"]] == [0, 1, 2]
        assert [option["is_correct"] for option in data["options"]] == [
            False,
            True,
            False,
        ]
        assert not old_ids & {option["id"] for option in data["options"]}
        assert MCQOption.objects.filter(problem_id=problem["id"]).count() == 3

        failed = api_client.patch(
            f"/api/v1/problems/{problem['id']}",
            {
                "options": [
                    {"text": "A", "is_correct": True},
                    {"text": "B", "is_correct": True},
                ]
            },
            format="json",
        )
        assert failed.status_code == 400
        assert "options" in error_fields(failed)
        assert MCQOption.objects.filter(problem_id=problem["id"]).count() == 3

    def test_patch_mcq_multiple_switch_validates_existing_options(
        self, api_client, recruiter
    ):
        multiple = _create(
            api_client,
            recruiter,
            mcq_payload(
                allow_multiple_answers=True,
                options=[
                    {"text": "A", "is_correct": True},
                    {"text": "B", "is_correct": True},
                ],
            ),
        )
        response = api_client.patch(
            f"/api/v1/problems/{multiple['id']}",
            {"allow_multiple_answers": False},
            format="json",
        )
        assert response.status_code == 400
        assert "options" in error_fields(response)

        response = api_client.patch(
            f"/api/v1/problems/{multiple['id']}",
            {
                "allow_multiple_answers": False,
                "options": [
                    {"text": "A", "is_correct": True},
                    {"text": "B", "is_correct": False},
                ],
            },
            format="json",
        )
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["allow_multiple_answers"] is False
        assert sum(1 for option in data["options"] if option["is_correct"]) == 1

    def test_problem_type_is_immutable(self, api_client, recruiter):
        coding = _create(api_client, recruiter, coding_payload())
        mcq = _create(api_client, recruiter, mcq_payload())
        written = _create(api_client, recruiter, written_payload())

        pairs = [
            (coding, "mcq"),
            (mcq, "written"),
            (written, "coding"),
        ]
        for problem, new_type in pairs:
            response = api_client.patch(
                f"/api/v1/problems/{problem['id']}",
                {"type": new_type},
                format="json",
            )
            assert response.status_code == 400
            assert "type" in error_fields(response)
            stored = Problem.objects.get(pk=problem["id"])
            assert stored.type == problem["type"]

        same = api_client.patch(
            f"/api/v1/problems/{coding['id']}",
            {"type": "coding", "points": 150},
            format="json",
        )
        assert same.status_code == 200
        assert same.json()["data"]["type"] == "coding"
        assert same.json()["data"]["points"] == 150

    def test_patch_rejects_wrong_type_fields_and_invalid_values(
        self, api_client, recruiter
    ):
        written = _create(api_client, recruiter, written_payload())
        for field, value in [
            ("constraints", "x"),
            ("allowed_languages", ["python"]),
            ("starter_code", {"python": "x"}),
            ("test_cases", [{"expected_output": "x"}]),
            ("options", [{"text": "A", "is_correct": True}]),
        ]:
            response = api_client.patch(
                f"/api/v1/problems/{written['id']}",
                {field: value},
                format="json",
            )
            assert response.status_code == 400, (field, response.json())
            assert field in error_fields(response)

        coding = _create(api_client, recruiter, coding_payload())
        protected = api_client.patch(
            f"/api/v1/problems/{coding['id']}",
            {"deleted_at": "2026-01-01"},
            format="json",
        )
        assert protected.status_code == 400
        assert "deleted_at" in error_fields(protected)

        response = api_client.patch(
            f"/api/v1/problems/{coding['id']}",
            {"points": 0, "title": "x" * 201},
            format="json",
        )
        assert response.status_code == 400
        fields = error_fields(response)
        assert {"points", "title"} <= fields

    def test_patch_unknown_fields_are_rejected(self, api_client, recruiter):
        problem = _create(api_client, recruiter, written_payload())
        response = api_client.patch(
            f"/api/v1/problems/{problem['id']}",
            {"company": str(uuid.uuid4()), "bogus": True},
            format="json",
        )
        assert response.status_code == 400
        assert {"company", "bogus"} <= error_fields(response)
        assert Problem.objects.get(pk=problem["id"]).title == problem["title"]


class TestProblemTags:
    def test_tags_are_normalized_deduped_and_reused_case_insensitively(
        self, api_client, recruiter
    ):
        first = _create(
            api_client,
            recruiter,
            written_payload(tags=["  Arrays  ", "Hash Table", "arrays"]),
        )
        assert [tag["name"] for tag in first["tags"]] == ["Arrays", "Hash Table"]
        assert Tag.objects.count() == 2
        tag_ids = {tag["name"]: tag["id"] for tag in first["tags"]}

        second = _create(
            api_client,
            recruiter,
            written_payload(
                title="Second", tags=["arrays", "HASH TABLE", "Graphs"]
            ),
        )
        second_map = {tag["name"]: tag["id"] for tag in second["tags"]}
        assert second_map["Arrays"] == tag_ids["Arrays"]
        assert second_map["Hash Table"] == tag_ids["Hash Table"]
        assert "Graphs" in second_map
        assert Tag.objects.count() == 3

        response = api_client.get("/api/v1/tags")
        assert response.status_code == 200
        assert response["Cache-Control"] == "no-store"
        body = response.json()
        assert body["success"] is True
        assert [tag["name"] for tag in body["data"]] == [
            "Arrays",
            "Graphs",
            "Hash Table",
        ]
        assert all(set(tag) == {"id", "name"} for tag in body["data"])

    def test_removing_tags_on_update(self, api_client, recruiter):
        problem = _create(
            api_client, recruiter, written_payload(tags=["one", "two"])
        )
        response = api_client.patch(
            f"/api/v1/problems/{problem['id']}",
            {"tags": []},
            format="json",
        )
        assert response.status_code == 200
        assert response.json()["data"]["tags"] == []
        assert Tag.objects.count() == 2


class TestProblemList:
    def _seed_four(self, api_client, recruiter):
        coding_a = _create(
            api_client,
            recruiter,
            coding_payload(
                title="Two Sum",
                statement="Find a pair that sums to target.",
                difficulty="easy",
                points=100,
                tags=["arrays"],
            ),
        )
        coding_b = _create(
            api_client,
            recruiter,
            coding_payload(
                title="Binary Search",
                statement="Search a sorted array.",
                difficulty="hard",
                points=300,
                tags=["search", "arrays"],
            ),
        )
        mcq = _create(
            api_client,
            recruiter,
            mcq_payload(
                title="HTTP Status",
                statement="Pick the status code.",
                difficulty="easy",
                points=50,
                tags=["web"],
            ),
        )
        written = _create(
            api_client,
            recruiter,
            written_payload(
                title="Design Cache",
                statement="Design a distributed cache.",
                difficulty="medium",
                points=200,
                tags=["system-design"],
            ),
        )
        return coding_a, coding_b, mcq, written

    def test_list_contract_scoping_and_no_store(
        self, api_client, recruiter, other_recruiter
    ):
        _create(api_client, other_recruiter, written_payload(title="Foreign"))
        _create(
            api_client,
            recruiter,
            written_payload(title="Owned", tags=["shared"]),
        )
        self._seed_four(api_client, recruiter)
        api_client.force_authenticate(recruiter)

        response = api_client.get("/api/v1/problems")
        assert response.status_code == 200
        assert response["Cache-Control"] == "no-store"
        body = response.json()
        assert body["success"] is True
        data = body["data"]
        assert set(data) == {"items", "meta"}
        assert set(data["meta"]) == {"page", "limit", "total", "totalPages"}
        assert data["meta"] == {
            "page": 1,
            "limit": 10,
            "total": 5,
            "totalPages": 1,
        }
        assert len(data["items"]) == 5
        for item in data["items"]:
            assert set(item) == LIST_ITEM_KEYS
            assert "statement" not in item
            assert "options" not in item
            assert "test_cases" not in item
            assert "images" not in item
            assert "is_correct" not in item
            assert isinstance(item["tags"], list)
            assert all(set(tag) == {"id", "name"} for tag in item["tags"])

    def test_pagination_meta_and_bounds(self, api_client, recruiter, company):
        for index in range(12):
            _orm_problem(company, title=f"Problem {index:02d}")
        api_client.force_authenticate(recruiter)
        response = api_client.get("/api/v1/problems?limit=5&page=2")
        assert response.status_code == 200
        data = response.json()["data"]
        assert len(data["items"]) == 5
        assert data["meta"] == {
            "page": 2,
            "limit": 5,
            "total": 12,
            "totalPages": 3,
        }
        last = api_client.get("/api/v1/problems?limit=5&page=3")
        data = last.json()["data"]
        assert len(data["items"]) == 2
        assert data["meta"]["page"] == 3

    def test_search_type_difficulty_and_tag_filters(
        self, api_client, recruiter
    ):
        self._seed_four(api_client, recruiter)
        arrays_tag = Tag.objects.get(name="arrays")

        def titles(query):
            response = api_client.get(f"/api/v1/problems?{query}")
            assert response.status_code == 200, response.json()
            return [item["title"] for item in response.json()["data"]["items"]]

        assert set(titles("search=two")) == {"Two Sum"}
        assert set(titles("search=sorted")) == {"Binary Search"}
        assert set(titles("search=WEB")) == {"HTTP Status"}
        assert set(titles("search=system-design")) == {"Design Cache"}
        assert titles("search=does-not-exist") == []

        assert set(titles("type=coding")) == {"Two Sum", "Binary Search"}
        assert titles("type=mcq") == ["HTTP Status"]
        assert titles("type=written") == ["Design Cache"]
        assert set(titles("difficulty=easy")) == {"Two Sum", "HTTP Status"}
        assert titles("type=coding&difficulty=hard") == ["Binary Search"]
        assert set(titles(f"tag={arrays_tag.id}")) == {
            "Two Sum",
            "Binary Search",
        }
        assert titles(f"tag={uuid.uuid4()}") == []
        assert set(titles("search=array&type=coding")) == {
            "Two Sum",
            "Binary Search",
        }

        response = api_client.get("/api/v1/problems?search=none-match")
        data = response.json()["data"]
        assert data["items"] == []
        assert data["meta"]["total"] == 0
        assert data["meta"]["totalPages"] == 0

    def test_sort_by_fields_and_order(self, api_client, recruiter, company):
        self._seed_four(api_client, recruiter)

        def titles(query):
            response = api_client.get(f"/api/v1/problems?{query}")
            assert response.status_code == 200, response.json()
            return [item["title"] for item in response.json()["data"]["items"]]

        assert titles("sortBy=points&order=asc") == [
            "HTTP Status",
            "Two Sum",
            "Design Cache",
            "Binary Search",
        ]
        assert titles("sortBy=points&order=desc") == [
            "Binary Search",
            "Design Cache",
            "Two Sum",
            "HTTP Status",
        ]
        assert titles("sortBy=title&order=asc") == [
            "Binary Search",
            "Design Cache",
            "HTTP Status",
            "Two Sum",
        ]
        assert titles("sortBy=title&order=desc") == [
            "Two Sum",
            "HTTP Status",
            "Design Cache",
            "Binary Search",
        ]

    def test_title_sort_is_case_insensitive(self, api_client, recruiter, company):
        for title in ("beta", "Alpha", "gamma"):
            _orm_problem(company, title=title)
        api_client.force_authenticate(recruiter)
        asc = api_client.get("/api/v1/problems?sortBy=title&order=asc")
        assert [item["title"] for item in asc.json()["data"]["items"]] == [
            "Alpha",
            "beta",
            "gamma",
        ]
        desc = api_client.get("/api/v1/problems?sortBy=title&order=desc")
        assert [item["title"] for item in desc.json()["data"]["items"]] == [
            "gamma",
            "beta",
            "Alpha",
        ]

    def test_created_and_updated_sorting(self, api_client, recruiter, company):
        first = _orm_problem(company, title="First")
        second = _orm_problem(company, title="Second")
        third = _orm_problem(company, title="Third")
        base = timezone.now()
        Problem.objects.filter(pk=first.pk).update(
            created_at=base - timedelta(days=3),
            updated_at=base - timedelta(days=1),
        )
        Problem.objects.filter(pk=second.pk).update(
            created_at=base - timedelta(days=2),
            updated_at=base - timedelta(days=3),
        )
        Problem.objects.filter(pk=third.pk).update(
            created_at=base - timedelta(days=1),
            updated_at=base - timedelta(days=2),
        )
        api_client.force_authenticate(recruiter)

        default = api_client.get("/api/v1/problems")
        assert [item["title"] for item in default.json()["data"]["items"]] == [
            "Third",
            "Second",
            "First",
        ]
        asc = api_client.get("/api/v1/problems?sortBy=createdAt&order=asc")
        assert [item["title"] for item in asc.json()["data"]["items"]] == [
            "First",
            "Second",
            "Third",
        ]
        updated = api_client.get("/api/v1/problems?sortBy=updatedAt&order=asc")
        assert [item["title"] for item in updated.json()["data"]["items"]] == [
            "Second",
            "Third",
            "First",
        ]

    @pytest.mark.parametrize(
        "query, field",
        [
            ("unknown=1", "unknown"),
            ("search=" + "x" * 201, "search"),
            ("type=essay", "type"),
            ("difficulty=expert", "difficulty"),
            ("tag=not-a-uuid", "tag"),
            ("sortBy=rating", "sortBy"),
            ("order=sideways", "order"),
            ("page=0", "page"),
            ("page=abc", "page"),
            ("limit=0", "limit"),
            ("limit=101", "limit"),
            ("limit=abc", "limit"),
        ],
    )
    def test_invalid_query_params_are_400(
        self, api_client, recruiter, query, field
    ):
        api_client.force_authenticate(recruiter)
        response = api_client.get(f"/api/v1/problems?{query}")
        assert response.status_code == 400, (query, response.json())
        assert field in error_fields(response)

    def test_blank_search_is_allowed(self, api_client, recruiter, company):
        _orm_problem(company)
        api_client.force_authenticate(recruiter)
        response = api_client.get("/api/v1/problems?search=%20%20")
        assert response.status_code == 200
        assert response.json()["data"]["meta"]["total"] == 1


class TestProblemSoftDelete:
    def test_delete_soft_deletes_and_hides_everywhere(
        self, api_client, recruiter
    ):
        problem = _create(api_client, recruiter, coding_payload())
        case_id = problem["test_cases"][0]["id"]
        response = api_client.delete(f"/api/v1/problems/{problem['id']}")
        assert response.status_code == 200, response.json()
        assert response["Cache-Control"] == "no-store"
        body = response.json()
        assert body == {
            "success": True,
            "message": "Problem deleted.",
            "data": {},
        }

        stored = Problem.all_objects.get(pk=problem["id"])
        assert stored.deleted_at is not None
        assert Problem.objects.filter(pk=problem["id"]).exists() is False

        listing = api_client.get("/api/v1/problems")
        assert listing.status_code == 200
        assert listing.json()["data"]["meta"]["total"] == 0

        assert api_client.get(f"/api/v1/problems/{problem['id']}").status_code == 404
        assert api_client.patch(
            f"/api/v1/problems/{problem['id']}",
            {"title": "Changed"},
            format="json",
        ).status_code == 404
        assert api_client.delete(f"/api/v1/problems/{problem['id']}").status_code == 404
        assert api_client.post(
            f"/api/v1/problems/{problem['id']}/test-cases",
            {"expected_output": "x"},
            format="json",
        ).status_code == 404
        assert api_client.patch(
            f"/api/v1/problems/{problem['id']}/test-cases/{case_id}",
            {"weight": 2},
            format="json",
        ).status_code == 404
        assert api_client.delete(
            f"/api/v1/problems/{problem['id']}/test-cases/{case_id}"
        ).status_code == 404
        assert stored.title == "Two Sum"
        assert TestCaseModel.objects.filter(pk=case_id).exists() is True

    def test_detail_exposes_hidden_cases_and_correct_answers(
        self, api_client, recruiter
    ):
        coding = _create(api_client, recruiter, coding_payload())
        detail = api_client.get(f"/api/v1/problems/{coding['id']}").json()["data"]
        assert any(case["is_sample"] is False for case in detail["test_cases"])
        assert all("expected_output" in case for case in detail["test_cases"])
        assert all("weight" in case for case in detail["test_cases"])

        mcq = _create(api_client, recruiter, mcq_payload())
        detail = api_client.get(f"/api/v1/problems/{mcq['id']}").json()["data"]
        assert any(option["is_correct"] for option in detail["options"])
        assert any(not option["is_correct"] for option in detail["options"])

    def test_demo_seed_is_idempotent(self):
        call_command("seed_demo_users")
        first_problems = Problem.objects.count()
        first_tags = Tag.objects.count()
        first_cases = TestCaseModel.objects.count()
        first_options = MCQOption.objects.count()
        assert first_problems >= 3
        assert first_tags >= 3
        assert first_cases >= 1
        assert first_options >= 2

        call_command("seed_demo_users")
        assert Problem.objects.count() == first_problems
        assert Tag.objects.count() == first_tags
        assert TestCaseModel.objects.count() == first_cases
        assert MCQOption.objects.count() == first_options

    def test_problem_seed_matches_demo_recruiter(self, api_client):
        call_command("seed_demo_users")
        demo = User.objects.get(email="recruiter@demo.devscore.test")
        api_client.force_authenticate(demo)
        response = api_client.get("/api/v1/problems?limit=100")
        assert response.status_code == 200
        items = response.json()["data"]["items"]
        assert len(items) >= 5
        types = {item["type"] for item in items}
        assert types == {"coding", "mcq", "written"}
        assert any(item["sample_test_case_count"] > 0 for item in items)
        assert any(item["hidden_test_case_count"] > 0 for item in items)
