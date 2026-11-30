"""Audit log append-only dengan rantai hash SHA-256 (Ps. 31: rekam aktivitas pemrosesan)."""
from __future__ import annotations

import hashlib
import json
from datetime import timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AuditEvent, utcnow

GENESIS = "0" * 64


def _digest(prev: str, at: str, actor: str, action: str, resource: str, detail: dict) -> str:
    body = json.dumps({"prev": prev, "at": at, "actor": actor, "action": action, "resource": resource, "detail": detail},
                      sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(body.encode()).hexdigest()


def record(s: Session, actor: str, action: str, resource: str, **detail) -> AuditEvent:
    last = s.scalars(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(1).with_for_update()).first()
    prev = last.hash if last else GENESIS
    at = utcnow()
    ev = AuditEvent(at=at, actor=actor, action=action, resource=resource, detail=detail, prev_hash=prev,
                    hash=_digest(prev, at.isoformat(), actor, action, resource, detail))
    s.add(ev)
    s.flush()
    return ev


def verify_chain(s: Session) -> tuple[bool, int | None]:
    """(utuh?, id event pertama yang rusak)."""
    prev = GENESIS
    for ev in s.scalars(select(AuditEvent).order_by(AuditEvent.id)):
        at = (ev.at if ev.at.tzinfo else ev.at.replace(tzinfo=timezone.utc)).isoformat()
        if ev.prev_hash != prev or ev.hash != _digest(prev, at, ev.actor, ev.action, ev.resource, ev.detail):
            return False, ev.id
        prev = ev.hash
    return True, None
