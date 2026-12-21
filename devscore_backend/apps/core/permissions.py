"""Reusable role and ownership permissions."""

from rest_framework.permissions import SAFE_METHODS, BasePermission


class HasRole(BasePermission):
    """Allow users whose role matches ``required_role`` (admins always pass)."""

    required_role: str | None = None

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.is_superuser or user.is_staff:
            return True
        return bool(self.required_role and user.role == self.required_role)


class IsCandidate(HasRole):
    required_role = "candidate"


class IsRecruiter(HasRole):
    required_role = "recruiter"


class HasExactRole(BasePermission):
    """Allow only users whose role matches, with no staff/admin bypass.

    Self-service profile endpoints use this so admins cannot read or mutate a
    candidate/company record just because they are staff.
    """

    required_role: str | None = None

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not (user and user.is_authenticated):
            return False
        return bool(self.required_role and user.role == self.required_role)


class IsCandidateSelf(HasExactRole):
    required_role = "candidate"


class IsRecruiterSelf(HasExactRole):
    required_role = "recruiter"


class IsAdmin(HasRole):
    required_role = "admin"


class IsOwner(BasePermission):
    """Object-level ownership check using ``owner_field`` (default ``user``)."""

    owner_field = "user"

    def has_object_permission(self, request, view, obj) -> bool:
        if request.method in SAFE_METHODS and getattr(view, "allow_public_read", False):
            return True
        owner = getattr(obj, self.owner_field, None)
        return owner == request.user
