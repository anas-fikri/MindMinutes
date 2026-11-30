"""Konsol Admin TI (peran `admin`, D-010): pengguna & peran, domain & pendaftaran, perangkat ruangan, glosarium, retensi.

Pemisahan tugas: admin TIDAK bisa membaca log audit maupun isi permintaan hak subjek data (itu peran `dpo`).
Semua perubahan tercatat di audit dengan pelaku admin yang bersangkutan.
"""
from __future__ import annotations

import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import audit
from ..auth.emailauth import DOMAIN_RE, AuthError, allowed_domains, domain_allowed, normalize_email, registration_policy, seed_from_env
from ..auth.roles import ROLES, count_with_role, roles_of, set_roles
from ..auth.sessions import revoke_all
from ..config import get_settings
from ..models import (
    AllowedDomain, AppSetting, AuditEvent, Device, GlossaryEntry, Meeting, PasswordCredential, Person, PersonIdentity, Recording, Room,
    WebSession,
)
from ..schemas import Camel
from ..security import pair_device
from .auth import actor, current_user
from .deps import get_db

router = APIRouter(prefix="/v1/admin")


def require_admin(u: Person = Depends(current_user), s: Session = Depends(get_db)) -> Person:
    if "admin" not in roles_of(s, u.id):
        raise HTTPException(403, "khusus admin")
    return u


# --- skema ------------------------------------------------------------------------------------------
class UserOut(Camel):
    id: str
    display_name: str
    email: str | None
    active: bool
    roles: list[str]
    has_password: bool
    sso: bool
    last_login_at: datetime | None


class UserCreate(BaseModel):
    display_name: str = Field(alias="displayName", min_length=2, max_length=100)
    email: str = Field(max_length=320)


class UserPatch(BaseModel):
    active: bool | None = None
    display_name: str | None = Field(default=None, alias="displayName", min_length=2, max_length=100)


class RolesIn(BaseModel):
    roles: list[str]


class DomainIn(BaseModel):
    domain: str = Field(max_length=253)


class PolicyIn(BaseModel):
    policy: str


class DeviceOut(Camel):
    id: str
    room_id: str
    room_name: str
    label: str
    created_at: datetime
    last_seen_at: datetime | None
    revoked_at: datetime | None


class DeviceIn(BaseModel):
    room_id: str = Field(alias="roomId")
    label: str = Field(min_length=2, max_length=200)


class GlossaryOut(Camel):
    id: int
    canonical: str
    variants: list[str]
    lang: str
    type: str


class GlossaryIn(BaseModel):
    canonical: str = Field(min_length=1, max_length=100)
    variants: list[str] = Field(default_factory=list, max_length=30)
    lang: str = Field(default="id", pattern=r"^(id|en|mix)$")
    type: str = Field(default="term", pattern=r"^(term|person|place|customer|code)$")


# --- pengguna & peran -------------------------------------------------------------------------------
def _user_out(s: Session, p: Person) -> UserOut:
    last = s.scalar(select(func.max(WebSession.created_at)).where(WebSession.person_id == p.id))
    sso = s.scalar(select(func.count()).select_from(PersonIdentity).where(PersonIdentity.person_id == p.id)) or 0
    return UserOut(id=p.id, display_name=p.display_name, email=p.email, active=p.active, roles=roles_of(s, p.id),
                   has_password=s.get(PasswordCredential, p.id) is not None, sso=sso > 0, last_login_at=last)


@router.get("/users", response_model=list[UserOut])
def users(q: str = "", a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    stmt = select(Person).order_by(Person.display_name)
    if q.strip():
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(func.lower(Person.display_name).like(like) | func.lower(Person.email).like(like))
    return [_user_out(s, p) for p in s.scalars(stmt.limit(500))]


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: UserCreate, a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    """Tambah ke direktori (untuk kebijakan 'hanya direktori'). Orangnya tetap harus membuktikan email saat daftar."""
    try:
        email = normalize_email(body.email)
    except AuthError as e:
        raise HTTPException(422, e.reason) from e
    if not domain_allowed(s, email):
        raise HTTPException(422, "domain_not_allowed")
    if s.scalars(select(Person).where(func.lower(Person.email) == email)).first():
        raise HTTPException(409, "email_exists")
    p = Person(id=f"u-{secrets.token_hex(6)}", display_name=body.display_name.strip(), email=email, active=True)
    s.add(p)
    s.flush()
    audit.record(s, actor(a), "person.created", f"person:{p.id}")
    return _user_out(s, p)


@router.patch("/users/{person_id}", response_model=UserOut)
def patch_user(person_id: str, body: UserPatch, a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    p = s.get(Person, person_id)
    if p is None:
        raise HTTPException(404, "pengguna tidak ada")
    if body.display_name is not None:
        p.display_name = body.display_name.strip()
        audit.record(s, actor(a), "person.renamed", f"person:{p.id}")
    if body.active is not None and body.active != p.active:
        if p.id == a.id and not body.active:
            raise HTTPException(409, "self")  # tidak bisa menonaktifkan diri sendiri
        p.active = body.active
        n = revoke_all(s, p.id) if not p.active else 0
        audit.record(s, actor(a), "person.activated" if p.active else "person.deactivated", f"person:{p.id}", sessions_revoked=n)
    return _user_out(s, p)


@router.put("/users/{person_id}/roles", response_model=UserOut)
def put_roles(person_id: str, body: RolesIn, a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    p = s.get(Person, person_id)
    if p is None:
        raise HTTPException(404, "pengguna tidak ada")
    if any(r not in ROLES for r in body.roles):
        raise HTTPException(422, "peran tidak dikenal")
    if "admin" in roles_of(s, p.id) and "admin" not in body.roles and count_with_role(s, "admin") <= 1:
        raise HTTPException(409, "last_admin")  # cegah sistem tanpa admin
    added, removed = set_roles(s, p.id, body.roles, actor(a))
    if added or removed:
        audit.record(s, actor(a), "role.changed", f"person:{p.id}", added=added, removed=removed)
    return _user_out(s, p)


@router.post("/users/{person_id}/revoke-sessions")
def revoke_sessions(person_id: str, a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    if s.get(Person, person_id) is None:
        raise HTTPException(404, "pengguna tidak ada")
    n = revoke_all(s, person_id)
    audit.record(s, actor(a), "auth.sessions_revoked", f"person:{person_id}", count=n)
    return {"revoked": n}


# --- domain & pendaftaran ---------------------------------------------------------------------------
@router.get("/settings")
def settings(a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    cfg = get_settings()
    seed_from_env(s, cfg)
    return {"registration": registration_policy(s, cfg), "domains": allowed_domains(s), "oidc": cfg.oidc_enabled,
            "sessionIdleMinutes": cfg.session_idle_minutes, "sessionMaxHours": cfg.session_max_hours, "mail": cfg.mail}


@router.post("/domains", status_code=201)
def add_domain(body: DomainIn, a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    d = body.domain.strip().lower().lstrip("@")
    if not DOMAIN_RE.match(d):
        raise HTTPException(422, "invalid_domain")
    if s.get(AllowedDomain, d) is None:
        s.add(AllowedDomain(domain=d, added_by=actor(a)))
        audit.record(s, actor(a), "domain.allowed", f"domain:{d}")
    s.flush()
    return {"domains": allowed_domains(s)}


@router.delete("/domains/{domain}")
def remove_domain(domain: str, a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    row = s.get(AllowedDomain, domain.lower())
    if row is None:
        raise HTTPException(404, "domain tidak ada")
    s.delete(row)
    s.flush()
    audit.record(s, actor(a), "domain.removed", f"domain:{row.domain}")
    return {"domains": allowed_domains(s)}


@router.put("/settings/registration")
def set_registration(body: PolicyIn, a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    if body.policy not in ("open", "directory", "off"):
        raise HTTPException(422, "kebijakan tidak dikenal")
    st = s.get(AppSetting, "registration") or AppSetting(key="registration")
    st.value, st.updated_by = {"policy": body.policy}, actor(a)
    s.add(st)
    audit.record(s, actor(a), "settings.registration", "settings:registration", policy=body.policy)
    return {"registration": body.policy}


# --- perangkat ruangan ------------------------------------------------------------------------------
@router.get("/rooms")
def rooms(a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    return [{"id": r.id, "name": r.name} for r in s.scalars(select(Room).order_by(Room.name))]


def _device_out(s: Session, d: Device) -> DeviceOut:
    room = s.get(Room, d.room_id)
    return DeviceOut(id=d.id, room_id=d.room_id, room_name=room.name if room else d.room_id, label=d.label, created_at=d.created_at,
                     last_seen_at=d.last_seen_at, revoked_at=d.revoked_at)


@router.get("/devices", response_model=list[DeviceOut])
def devices(a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    return [_device_out(s, d) for d in s.scalars(select(Device).order_by(Device.created_at.desc()))]


@router.post("/devices", status_code=201)
def pair(body: DeviceIn, a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    """Token tampil SEKALI di respons ini; engine hanya menyimpan SHA-256-nya."""
    if s.get(Room, body.room_id) is None:
        raise HTTPException(404, "ruangan tidak ada")
    dev, token = pair_device(s, body.room_id, body.label.strip())
    audit.record(s, actor(a), "device.paired", f"device:{dev.id}", room=body.room_id)
    return {"device": _device_out(s, dev).model_dump(mode="json", by_alias=True), "token": token}


@router.post("/devices/{device_id}/revoke", response_model=DeviceOut)
def revoke_device(device_id: str, a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    from ..models import utcnow
    d = s.get(Device, device_id)
    if d is None:
        raise HTTPException(404, "perangkat tidak ada")
    if d.revoked_at is None:
        d.revoked_at = utcnow()
        audit.record(s, actor(a), "device.revoked", f"device:{d.id}")
    return _device_out(s, d)


# --- glosarium --------------------------------------------------------------------------------------
@router.get("/glossary", response_model=list[GlossaryOut])
def glossary(a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    return [GlossaryOut(id=g.id, canonical=g.canonical, variants=g.variants or [], lang=g.lang, type=g.type)
            for g in s.scalars(select(GlossaryEntry).order_by(GlossaryEntry.canonical))]


@router.post("/glossary", response_model=GlossaryOut, status_code=201)
def add_glossary(body: GlossaryIn, a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    canon = body.canonical.strip()
    if s.scalars(select(GlossaryEntry).where(func.lower(GlossaryEntry.canonical) == canon.lower())).first():
        raise HTTPException(409, "istilah sudah ada")
    variants = sorted({v.strip().lower() for v in body.variants if v.strip() and v.strip().lower() != canon.lower()})
    g = GlossaryEntry(canonical=canon, variants=variants, lang=body.lang, type=body.type, context_hint=True)
    s.add(g)
    s.flush()
    audit.record(s, actor(a), "glossary.added", f"glossary:{g.id}", canonical=canon)
    return GlossaryOut(id=g.id, canonical=g.canonical, variants=g.variants, lang=g.lang, type=g.type)


@router.delete("/glossary/{entry_id}", status_code=204)
def delete_glossary(entry_id: int, a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    g = s.get(GlossaryEntry, entry_id)
    if g is None:
        raise HTTPException(404, "istilah tidak ada")
    s.delete(g)
    audit.record(s, actor(a), "glossary.removed", f"glossary:{entry_id}", canonical=g.canonical)
    return Response(status_code=204)


# --- retensi (baca saja; nilai ditetapkan kebijakan, O-003) -----------------------------------------
@router.get("/retention")
def retention(a: Person = Depends(require_admin), s: Session = Depends(get_db)):
    cfg = get_settings()
    default_days = Meeting.__table__.c.retention_days_audio.default.arg
    stored = s.scalar(select(func.count()).select_from(Recording).where(Recording.audio_purged_at.is_(None), Recording.finished_at.is_not(None))) or 0
    last = s.scalars(select(AuditEvent).where(AuditEvent.action.like("retention.%")).order_by(AuditEvent.id.desc()).limit(1)).first()
    return {"audioDaysDefault": default_days, "confidentialPurgeOnPublish": True, "voiceprintIdleDays": cfg.voiceprint_idle_days,
            "sessionIdleMinutes": cfg.session_idle_minutes, "sessionMaxHours": cfg.session_max_hours, "dsrSlaHours": cfg.dsr_sla_hours,
            "recordingsWithAudio": stored, "lastPurgeAt": last.at if last else None}
