"""Django admin registrations for assessments."""

from django.contrib import admin

from .models import Assessment, AssessmentQuestion


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "status",
        "company",
        "duration_minutes",
        "pass_mark",
        "created_at",
        "published_at",
    )
    list_filter = ("status", "deleted_at", "created_at")
    search_fields = ("title", "instructions", "company__name")
    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
        "deleted_at",
        "published_at",
        "closed_at",
        "archived_at",
    )


@admin.register(AssessmentQuestion)
class AssessmentQuestionAdmin(admin.ModelAdmin):
    list_display = ("assessment", "problem", "order", "points", "created_at")
    list_filter = ("assessment__status",)
    search_fields = ("assessment__title", "problem__title")
    readonly_fields = ("id", "created_at", "updated_at", "snapshot")
