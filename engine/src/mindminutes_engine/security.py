"""Token perangkat ruang rapat (hasil pairing admin). Disimpan sebagai SHA-256."""
from __future__ import annotations

import hashlib
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Device, Person, UserToken, utcnow


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def pair_device(s: Session, room_id: str, label: str) -> tuple[Device, str]:
    token = "mmd_" + secrets.token_urlsafe(32)
    dev = Device(room_id=room_id, label=label, token_hash=hash_token(token))
    s.add(dev)
    s.flush()
    return dev, token  # token hanya ditampilkan sekali


def authenticate(s: Session, token: str | None) -> Device | None:
    if not token:
        return None
    dev = s.scalars(select(Device).where(Device.token_hash == hash_token(token))).first()
    if dev is None or dev.revoked_at is not None:
        return None
    dev.last_seen_at = utcnow()
    return dev


def issue_user_token(s: Session, person_id: str, label: str = "") -> tuple[UserToken, str]:
    """Dev/PoC. Produksi: ganti dengan validasi token OIDC dari IdP (SSO perusahaan)."""
    token = "mmu_" + secrets.token_urlsafe(32)
    ut = UserToken(person_id=person_id, token_hash=hash_token(token), label=label)
    s.add(ut)
    s.flush()
    return ut, token


def authenticate_user(s: Session, token: str | None) -> Person | None:
    if not token or not token.startswith("mmu_"):
        return None
    ut = s.scalars(select(UserToken).where(UserToken.token_hash == hash_token(token))).first()
    if ut is None or ut.revoked_at is not None:
        return None
    ut.last_seen_at = utcnow()
    p = s.get(Person, ut.person_id)
    return p if p and p.active else None
