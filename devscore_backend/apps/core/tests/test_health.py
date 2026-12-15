import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_endpoint_uses_success_envelope():
    response = APIClient().get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "message": "Operation successful",
        "data": {
            "status": "ok",
            "database": "ok",
            "version": "0.1.0",
        },
    }


@pytest.mark.django_db
def test_unknown_api_route_uses_error_envelope():
    response = APIClient().get("/api/v1/not-a-real-route")

    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["message"]
    assert isinstance(body["errors"], list)
