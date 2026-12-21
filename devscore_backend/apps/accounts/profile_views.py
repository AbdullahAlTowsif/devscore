"""Candidate self-service profile endpoint."""

from __future__ import annotations

from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsNotDemo
from apps.accounts.profile_serializers import (
    CandidateProfileSerializer,
    CandidateProfileUpdateSerializer,
)
from apps.accounts.profile_services import (
    get_or_create_candidate_profile,
    serialize_candidate_profile,
    update_candidate_profile,
)
from apps.core.permissions import IsCandidateSelf


def _envelope(data: Any, message: str) -> Response:
    return Response({"success": True, "message": message, "data": data})


class CandidateProfileMeView(APIView):
    permission_classes = [IsAuthenticated, IsCandidateSelf]

    def get_permissions(self):
        permissions = [permission() for permission in self.permission_classes]
        if self.request.method not in SAFE_METHODS:
            permissions.append(IsNotDemo())
        return permissions

    @extend_schema(responses={200: CandidateProfileSerializer})
    def get(self, request: Request) -> Response:
        profile = get_or_create_candidate_profile(request.user)
        response = _envelope(
            serialize_candidate_profile(profile),
            "Candidate profile retrieved.",
        )
        response["Cache-Control"] = "no-store"
        return response

    @extend_schema(
        request=CandidateProfileUpdateSerializer,
        responses={200: CandidateProfileSerializer},
    )
    def patch(self, request: Request) -> Response:
        serializer = CandidateProfileUpdateSerializer(
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        data = update_candidate_profile(request.user, serializer.validated_data)
        response = _envelope(
            CandidateProfileSerializer(data).data,
            "Candidate profile updated.",
        )
        response["Cache-Control"] = "no-store"
        return response
