"""Scoped throttles reused by later feature apps."""

from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class LoginRateThrottle(AnonRateThrottle):
    scope = "login"


class ContactRateThrottle(AnonRateThrottle):
    scope = "contact"


class CodeRunRateThrottle(UserRateThrottle):
    scope = "code_run"


class CodeSubmitRateThrottle(UserRateThrottle):
    scope = "code_submit"


class InvitationRateThrottle(UserRateThrottle):
    scope = "invitations"
