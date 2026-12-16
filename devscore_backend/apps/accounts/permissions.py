"""Account-level permissions."""

from rest_framework.permissions import BasePermission


class IsNotDemo(BasePermission):
    """Demo accounts are read-only for privileged mutations."""

    message = "Demo accounts cannot perform this action."

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and not getattr(user, "is_demo", False)
        )
