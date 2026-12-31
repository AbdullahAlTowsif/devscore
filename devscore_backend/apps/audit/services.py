"""Audit recording helper."""

from __future__ import annotations

from typing import Any

from .models import AuditLog


def record_audit(
    *,
    actor: Any,
    action: str,
    target_type: str,
    target_id: Any,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    ip: str = "",
) -> AuditLog:
    """Persist a compact audit entry for a privileged action."""
    resolved_actor = (
        actor
        if actor is not None and getattr(actor, "is_authenticated", False)
        else None
    )
    return AuditLog.objects.create(
        actor=resolved_actor,
        action=action,
        target_type=target_type,
        target_id=target_id,
        before=dict(before or {}),
        after=dict(after or {}),
        ip=(ip or "")[:45],
    )
