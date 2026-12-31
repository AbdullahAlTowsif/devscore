"""Read-only Django admin registration for audit entries."""

from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = (
        "action",
        "target_type",
        "target_id",
        "actor",
        "ip",
        "created_at",
    )
    list_filter = ("action", "target_type", "created_at")
    search_fields = ("action", "target_id", "actor__email", "ip")
    readonly_fields = (
        "id",
        "actor",
        "action",
        "target_type",
        "target_id",
        "before",
        "after",
        "ip",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request, obj=None) -> bool:
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        return False
