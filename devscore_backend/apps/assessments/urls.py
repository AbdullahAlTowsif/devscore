"""Assessment URLs (no trailing slashes)."""

from django.urls import path

from .views import (
    AssessmentArchiveView,
    AssessmentCloseView,
    AssessmentDetailView,
    AssessmentDuplicateView,
    AssessmentListCreateView,
    AssessmentPublishView,
    AssessmentQuestionsView,
)

app_name = "assessments"

urlpatterns = [
    path("assessments", AssessmentListCreateView.as_view(), name="assessment-list"),
    path(
        "assessments/<uuid:assessment_id>",
        AssessmentDetailView.as_view(),
        name="assessment-detail",
    ),
    path(
        "assessments/<uuid:assessment_id>/questions",
        AssessmentQuestionsView.as_view(),
        name="assessment-questions",
    ),
    path(
        "assessments/<uuid:assessment_id>/publish",
        AssessmentPublishView.as_view(),
        name="assessment-publish",
    ),
    path(
        "assessments/<uuid:assessment_id>/close",
        AssessmentCloseView.as_view(),
        name="assessment-close",
    ),
    path(
        "assessments/<uuid:assessment_id>/archive",
        AssessmentArchiveView.as_view(),
        name="assessment-archive",
    ),
    path(
        "assessments/<uuid:assessment_id>/duplicate",
        AssessmentDuplicateView.as_view(),
        name="assessment-duplicate",
    ),
]
