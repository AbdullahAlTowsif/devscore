from __future__ import annotations

import pytest

from apps.problems.models import Problem
from apps.problems.models import TestCase as TestCaseModel

from .conftest import coding_payload, error_fields, mcq_payload, written_payload

pytestmark = pytest.mark.django_db


def _create_problem(api_client, user, payload=None):
    api_client.force_authenticate(user)
    response = api_client.post(
        "/api/v1/problems", payload or coding_payload(), format="json"
    )
    assert response.status_code == 201, response.json()
    return response.json()["data"]


class TestTestCaseCreate:
    def test_add_test_case_with_defaults(self, api_client, recruiter):
        problem = _create_problem(api_client, recruiter)
        response = api_client.post(
            f"/api/v1/problems/{problem['id']}/test-cases",
            {"expected_output": "42"},
            format="json",
        )
        assert response.status_code == 201, response.json()
        assert response["Cache-Control"] == "no-store"
        body = response.json()
        assert body["success"] is True
        assert body["message"] == "Test case created."
        data = body["data"]
        assert set(data) == {
            "id",
            "input",
            "expected_output",
            "is_sample",
            "weight",
        }
        assert data["input"] == ""
        assert data["expected_output"] == "42"
        assert data["is_sample"] is False
        assert data["weight"] == 1
        stored = TestCaseModel.objects.get(pk=data["id"])
        assert str(stored.problem_id) == problem["id"]

    def test_add_hidden_and_sample_test_cases(self, api_client, recruiter):
        problem = _create_problem(api_client, recruiter)
        response = api_client.post(
            f"/api/v1/problems/{problem['id']}/test-cases",
            {
                "input": "1 2\n",
                "expected_output": "3\n",
                "is_sample": True,
                "weight": 5,
            },
            format="json",
        )
        assert response.status_code == 201, response.json()
        data = response.json()["data"]
        assert data["input"] == "1 2\n"
        assert data["expected_output"] == "3\n"
        assert data["is_sample"] is True
        assert data["weight"] == 5

        detail = api_client.get(f"/api/v1/problems/{problem['id']}")
        detail_data = detail.json()["data"]
        assert detail_data["test_case_count"] == 3
        assert detail_data["sample_test_case_count"] == 2
        assert detail_data["hidden_test_case_count"] == 1

    @pytest.mark.parametrize(
        "payload, field",
        [
            ({}, "expected_output"),
            ({"expected_output": ""}, "expected_output"),
            ({"expected_output": "   "}, "expected_output"),
            ({"expected_output": "x" * 5001}, "expected_output"),
            ({"expected_output": "x", "input": "x" * 5001}, "input"),
            ({"expected_output": "x", "weight": 0}, "weight"),
            ({"expected_output": "x", "weight": 101}, "weight"),
            ({"expected_output": "x", "is_sample": "maybe"}, "is_sample"),
            ({"expected_output": "x", "id": "client"}, "id"),
            ({"expected_output": "x", "problem": "client"}, "problem"),
            ({"expected_output": "x", "created_at": "now"}, "created_at"),
            ({"expected_output": "x", "updated_at": "now"}, "updated_at"),
            ({"expected_output": "x", "unknown": 1}, "unknown"),
        ],
    )
    def test_invalid_test_case_payload_is_rejected(
        self, api_client, recruiter, payload, field
    ):
        problem = _create_problem(api_client, recruiter)
        response = api_client.post(
            f"/api/v1/problems/{problem['id']}/test-cases",
            payload,
            format="json",
        )
        assert response.status_code == 400, response.json()
        assert field in error_fields(response)
        assert TestCaseModel.objects.filter(problem_id=problem["id"]).count() == 2

    @pytest.mark.parametrize(
        "payload",
        [mcq_payload(), written_payload()],
    )
    def test_add_test_case_rejected_for_non_coding_problem(
        self, api_client, recruiter, payload
    ):
        problem = _create_problem(api_client, recruiter, payload)
        response = api_client.post(
            f"/api/v1/problems/{problem['id']}/test-cases",
            {"expected_output": "x"},
            format="json",
        )
        assert response.status_code == 400
        assert "type" in error_fields(response)
        assert TestCaseModel.objects.count() == 0

    def test_maximum_fifty_test_cases(self, api_client, recruiter):
        problem = _create_problem(
            api_client, recruiter, coding_payload(test_cases=[])
        )
        stored = Problem.objects.get(pk=problem["id"])
        TestCaseModel.objects.bulk_create(
            [
                TestCaseModel(problem=stored, expected_output=str(index))
                for index in range(49)
            ]
        )
        accepted = api_client.post(
            f"/api/v1/problems/{problem['id']}/test-cases",
            {"expected_output": "fiftieth"},
            format="json",
        )
        assert accepted.status_code == 201, accepted.json()
        response = api_client.post(
            f"/api/v1/problems/{problem['id']}/test-cases",
            {"expected_output": "overflow"},
            format="json",
        )
        assert response.status_code == 400
        assert "test_cases" in error_fields(response)
        assert TestCaseModel.objects.filter(problem=stored).count() == 50


class TestTestCaseUpdateDelete:
    def _problem_and_case(self, api_client, recruiter):
        problem = _create_problem(api_client, recruiter)
        response = api_client.post(
            f"/api/v1/problems/{problem['id']}/test-cases",
            {
                "input": "in",
                "expected_output": "out",
                "is_sample": True,
                "weight": 2,
            },
            format="json",
        )
        assert response.status_code == 201, response.json()
        return problem, response.json()["data"]

    def test_patch_test_case_is_partial(self, api_client, recruiter):
        problem, case = self._problem_and_case(api_client, recruiter)
        response = api_client.patch(
            f"/api/v1/problems/{problem['id']}/test-cases/{case['id']}",
            {"weight": 7},
            format="json",
        )
        assert response.status_code == 200, response.json()
        assert response["Cache-Control"] == "no-store"
        body = response.json()
        assert body["message"] == "Test case updated."
        data = body["data"]
        assert data["id"] == case["id"]
        assert data["input"] == "in"
        assert data["expected_output"] == "out"
        assert data["is_sample"] is True
        assert data["weight"] == 7

        response = api_client.patch(
            f"/api/v1/problems/{problem['id']}/test-cases/{case['id']}",
            {
                "input": "new-in",
                "expected_output": "new-out",
                "is_sample": False,
            },
            format="json",
        )
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["input"] == "new-in"
        assert data["expected_output"] == "new-out"
        assert data["is_sample"] is False
        assert data["weight"] == 7

    @pytest.mark.parametrize(
        "payload, field",
        [
            ({"expected_output": ""}, "expected_output"),
            ({"expected_output": "   "}, "expected_output"),
            ({"expected_output": "x" * 5001}, "expected_output"),
            ({"input": "x" * 5001}, "input"),
            ({"weight": 0}, "weight"),
            ({"weight": 101}, "weight"),
            ({"is_sample": "maybe"}, "is_sample"),
            ({"id": "client"}, "id"),
            ({"problem": "client"}, "problem"),
            ({"created_at": "client"}, "created_at"),
            ({"updated_at": "client"}, "updated_at"),
            ({"type": "coding"}, "type"),
            ({"bogus": True}, "bogus"),
        ],
    )
    def test_invalid_test_case_patch_is_rejected(
        self, api_client, recruiter, payload, field
    ):
        problem, case = self._problem_and_case(api_client, recruiter)
        response = api_client.patch(
            f"/api/v1/problems/{problem['id']}/test-cases/{case['id']}",
            payload,
            format="json",
        )
        assert response.status_code == 400, response.json()
        assert field in error_fields(response)
        stored = TestCaseModel.objects.get(pk=case["id"])
        assert stored.weight == 2
        assert stored.expected_output == "out"

    def test_delete_test_case_hard_deletes(self, api_client, recruiter):
        problem, case = self._problem_and_case(api_client, recruiter)
        response = api_client.delete(
            f"/api/v1/problems/{problem['id']}/test-cases/{case['id']}"
        )
        assert response.status_code == 200, response.json()
        assert response["Cache-Control"] == "no-store"
        assert response.json() == {
            "success": True,
            "message": "Test case deleted.",
            "data": {},
        }
        assert not TestCaseModel.objects.filter(pk=case["id"]).exists()

        second = api_client.delete(
            f"/api/v1/problems/{problem['id']}/test-cases/{case['id']}"
        )
        assert second.status_code == 404

        detail = api_client.get(f"/api/v1/problems/{problem['id']}")
        assert detail.json()["data"]["test_case_count"] == 2

    def test_foreign_company_test_case_returns_404(
        self, api_client, recruiter, other_recruiter
    ):
        own_problem, _ = self._problem_and_case(api_client, recruiter)
        other_problem = _create_problem(api_client, other_recruiter)
        created = api_client.post(
            f"/api/v1/problems/{other_problem['id']}/test-cases",
            {"expected_output": "other"},
            format="json",
        )
        other_case = created.json()["data"]

        api_client.force_authenticate(recruiter)
        assert api_client.patch(
            f"/api/v1/problems/{other_problem['id']}/test-cases/{other_case['id']}",
            {"weight": 3},
            format="json",
        ).status_code == 404
        assert api_client.delete(
            f"/api/v1/problems/{other_problem['id']}/test-cases/{other_case['id']}"
        ).status_code == 404
        assert api_client.patch(
            f"/api/v1/problems/{own_problem['id']}/test-cases/{other_case['id']}",
            {"weight": 3},
            format="json",
        ).status_code == 404
        assert TestCaseModel.objects.get(pk=other_case["id"]).weight == 1
