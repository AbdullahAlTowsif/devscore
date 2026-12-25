"""Django admin registrations for the problem bank."""

from django.contrib import admin

from .models import MCQOption, Problem, Tag, TestCase


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name", "created_at")
    search_fields = ("name",)
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(Problem)
class ProblemAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "type",
        "difficulty",
        "points",
        "company",
        "deleted_at",
        "created_at",
    )
    list_filter = ("type", "difficulty", "deleted_at")
    search_fields = ("title", "statement", "company__name")
    readonly_fields = ("id", "created_at", "updated_at", "deleted_at")
    filter_horizontal = ("tags",)


@admin.register(MCQOption)
class MCQOptionAdmin(admin.ModelAdmin):
    list_display = ("problem", "order", "text", "is_correct")
    list_filter = ("is_correct",)
    search_fields = ("text", "problem__title")
    readonly_fields = ("id",)


@admin.register(TestCase)
class TestCaseAdmin(admin.ModelAdmin):
    list_display = ("problem", "is_sample", "weight", "created_at")
    list_filter = ("is_sample",)
    search_fields = ("problem__title", "expected_output")
    readonly_fields = ("id", "created_at", "updated_at")
