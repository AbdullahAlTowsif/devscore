from __future__ import annotations

import uuid

import pytest
from django.contrib import admin

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.services import record_audit

pytestmark = pytest.mark.django_db


def test_record_audit_persists_actor_target_summaries_and_ip():
    actor = User.objects.create_user(
        email="recruiter@example.com",
        password="StrongPass123!",
        role=User.Role.RECRUITER,
        is_verified=True,
    )
    target_id = uuid.uuid4()
    entry = record_audit(
        actor=actor,
        action="assessment.published",
        target_type="assessment",
        target_id=target_id,
        before={"status": "draft"},
        after={"status": "published"},
        ip="203.0.113.10",
    )
    entry.refresh_from_db()
    assert entry.actor == actor
    assert entry.action == "assessment.published"
    assert entry.target_type == "assessment"
    assert entry.target_id == target_id
    assert entry.before == {"status": "draft"}
    assert entry.after == {"status": "published"}
    assert entry.ip == "203.0.113.10"
    assert AuditLog.objects.count() == 1


def test_record_audit_ignores_unauthenticated_actor():
    entry = record_audit(
        actor=None,
        action="assessment.deleted",
        target_type="assessment",
        target_id=uuid.uuid4(),
    )
    assert entry.actor is None
    assert entry.before == {}
    assert entry.after == {}
    assert entry.ip == ""


def test_audit_log_registered_in_admin():
    assert AuditLog in admin.site._registry
