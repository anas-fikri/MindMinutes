"""Konsol DPO (peran `dpo`, D-010): antrean permintaan hak subjek data dengan SLA, dan log audit (hanya baca).

- SLA dihitung server: overdue (lewat tenggat), soon (≤24 jam), ok, done.
- Selesai/Tolak wajib jawaban untuk pemohon (tampil di Privasi Saya pemohon). Status akhir tidak bisa diubah lagi.
- Log audit: tidak ada endpoint tulis/hapus. Verifikasi rantai hash bisa dijalankan kapan saja.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import audit
from ..auth.roles import roles_of
from ..models import AuditEvent, DataRequest, Meeting, Person, utcnow
from ..schemas import Camel
from .auth import actor, current_user
from .deps import get_db

router = APIRouter(prefix="/v1/dpo")
ACTIVE = ("open", "in_progress")
FINAL = ("done", "rejected")
SOON = timedelta(hours=24)


def require_dpo(u: Person = Depends(current_user), s: Session = Depends(get_db)) -> Person:
    if "dpo" not in roles_of(s, u.id):
        raise HTTPException(403, "khusus DPO")
    return u


def _aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def sla_state(r: DataRequest, now: datetime | None = None) -> str:
    if r.status in FINAL:
        return "done"
    left = _aware(r.due_at) - (now or utcnow())
    return "overdue" if left.total_seconds() < 0 else "soon" if left <= SOON else "ok"


class DsrOut(Camel):
    id: str
    kind: str
    status: str
    sla: str
    person_id: str
    person_name: str
    person_email: str | None
    meeting_id: str | None
    meeting_title: str | None
    details: str
    created_at: datetime
    due_at: datetime
    resolved_at: datetime | None
    resolution: str


class DsrPatch(BaseModel):
    status: str = Field(pattern=r"^(in_progress|done|rejected)$")
    resolution: str = Field(default="", max_length=2000)


class AuditRow(Camel):
    id: int
    at: datetime
    actor: str
    actor_label: str
    action: str
    resource: str
    detail: dict


def _dsr_out(s: Session, r: DataRequest, now: datetime) -> DsrOut:
    p = s.get(Person, r.person_id)
    m = s.get(Meeting, r.meeting_id) if r.meeting_id else None
    return DsrOut(id=r.id, kind=r.kind, status=r.status, sla=sla_state(r, now), person_id=r.person_id, person_name=p.display_name if p else r.person_id,
                  person_email=p.email if p else None, meeting_id=r.meeting_id, meeting_title=m.title if m else None, details=r.details,
                  created_at=r.created_at, due_at=r.due_at, resolved_at=r.resolved_at, resolution=r.resolution)


@router.get("/summary")
def summary(u: Person = Depends(require_dpo), s: Session = Depends(get_db)):
    now = utcnow()
    active = list(s.scalars(select(DataRequest).where(DataRequest.status.in_(ACTIVE))))
    states = [sla_state(r, now) for r in active]
    since = now - timedelta(days=30)
    return {
        "overdue": states.count("overdue"), "dueSoon": states.count("soon"),
        "open": sum(1 for r in active if r.status == "open"), "inProgress": sum(1 for r in active if r.status == "in_progress"),
        "closed30d": s.scalar(select(func.count()).select_from(DataRequest).where(DataRequest.status.in_(FINAL), DataRequest.resolved_at >= since)) or 0,
        "auditEvents24h": s.scalar(select(func.count()).select_from(AuditEvent).where(AuditEvent.at >= now - timedelta(hours=24))) or 0,
    }


@router.get("/requests", response_model=list[DsrOut])
def requests(status: str = Query("active", pattern=r"^(active|closed|all)$"), u: Person = Depends(require_dpo), s: Session = Depends(get_db)):
    q = select(DataRequest)
    if status == "active":
        q = q.where(DataRequest.status.in_(ACTIVE)).order_by(DataRequest.due_at)
    elif status == "closed":
        q = q.where(DataRequest.status.in_(FINAL)).order_by(DataRequest.resolved_at.desc())
    else:
        q = q.order_by(DataRequest.created_at.desc())
    now = utcnow()
    return [_dsr_out(s, r, now) for r in s.scalars(q.limit(500))]


@router.patch("/requests/{request_id}", response_model=DsrOut)
def update_request(request_id: str, body: DsrPatch, u: Person = Depends(require_dpo), s: Session = Depends(get_db)):
    r = s.get(DataRequest, request_id)
    if r is None:
        raise HTTPException(404, "permintaan tidak ada")
    if r.status in FINAL:
        raise HTTPException(409, "permintaan sudah ditutup")
    if body.status in FINAL and len(body.resolution.strip()) < 10:
        raise HTTPException(422, "resolution_required")  # pemohon berhak tahu keputusannya
    r.status = body.status
    if body.resolution.strip():
        r.resolution = body.resolution.strip()
    if body.status in FINAL:
        r.resolved_at = utcnow()
    audit.record(s, actor(u), "dsr.updated", f"dsr:{r.id}", status=r.status, sla=sla_state(r))
    return _dsr_out(s, r, utcnow())


def _label(s: Session, cache: dict[str, str], a: str) -> str:
    if a not in cache:
        if a.startswith("person:"):
            p = s.get(Person, a.split(":", 1)[1])
            cache[a] = p.display_name if p else a
        else:
            cache[a] = {"system:retention": "Sistem (retensi)", "system:auth": "Sistem (keamanan)", "anonymous": "Tidak dikenal"}.get(
                a, a.replace("admin:", "Admin · "))
    return cache[a]


@router.get("/audit")
def audit_log(action: str = "", actor_q: str = Query("", alias="actor"), q: str = "", before: int | None = None,
              limit: int = Query(50, ge=1, le=200), u: Person = Depends(require_dpo), s: Session = Depends(get_db)):
    """Terbaru dulu, paginasi kursor (`before` = id terakhir yang sudah ditampilkan)."""
    stmt = select(AuditEvent).order_by(AuditEvent.id.desc())
    if before:
        stmt = stmt.where(AuditEvent.id < before)
    if action:
        stmt = stmt.where(AuditEvent.action.like(f"{action}%") if action.endswith(".") else AuditEvent.action == action)
    if actor_q:
        stmt = stmt.where(AuditEvent.actor == actor_q)
    if q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(AuditEvent.resource.like(like), AuditEvent.actor.like(like)))
    rows = list(s.scalars(stmt.limit(limit + 1)))
    more = len(rows) > limit
    rows = rows[:limit]
    cache: dict[str, str] = {}
    items = [AuditRow(id=e.id, at=e.at, actor=e.actor, actor_label=_label(s, cache, e.actor), action=e.action, resource=e.resource,
                      detail=e.detail or {}).model_dump(mode="json", by_alias=True) for e in rows]
    return {"items": items, "nextBefore": rows[-1].id if more and rows else None}


@router.get("/audit/actions")
def audit_actions(u: Person = Depends(require_dpo), s: Session = Depends(get_db)):
    return sorted(a for (a,) in s.execute(select(AuditEvent.action).distinct()))


@router.get("/audit/verify")
def audit_verify(u: Person = Depends(require_dpo), s: Session = Depends(get_db)):
    ok, broken = audit.verify_chain(s)
    total = s.scalar(select(func.count()).select_from(AuditEvent)) or 0
    audit.record(s, actor(u), "audit.verified", "audit:chain", ok=ok, count=total)
    return {"ok": ok, "brokenAt": broken, "count": total}
