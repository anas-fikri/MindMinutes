"""Sesi web, pemetaan akun SSO → Person, dan transaksi login.

- ID sesi 256-bit acak di cookie HttpOnly; database hanya menyimpan SHA-256-nya (bocor DB ≠ bocor sesi).
- Batas idle (default 60 menit) + batas absolut (default 10 jam), bisa dicabut kapan saja.
- Tanpa auto-provisioning: akun SSO hanya bisa masuk bila Person-nya sudah ada di direktori.
"""
from __future__ import annotations

import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import LoginTransaction, Person, PersonIdentity, WebSession, utcnow
from .oidc import OidcError

TX_TTL = timedelta(minutes=10)
TOUCH_EVERY = timedelta(minutes=1)


def sha256(v: str) -> str:
    return hashlib.sha256(v.encode()).hexdigest()


def _aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


# --- sesi -----------------------------------------------------------------------------------------
def create_session(s: Session, cfg: Settings, person_id: str, method: str = "oidc", id_token: str | None = None) -> tuple[WebSession, str]:
    sid = secrets.token_urlsafe(32)
    now = utcnow()
    ws = WebSession(session_hash=sha256(sid), person_id=person_id, method=method, created_at=now, last_seen_at=now,
                    expires_at=now + timedelta(hours=cfg.session_max_hours))
    s.add(ws)
    s.flush()  # butuh ws.id untuk AAD
    if id_token:
        nonce = os.urandom(12)
        ws.id_token_enc = nonce + AESGCM(cfg.key("session")).encrypt(nonce, id_token.encode(), ws.id.encode())
    return ws, sid


def take_id_token(cfg: Settings, ws: WebSession) -> str | None:
    """Ambil ID token untuk id_token_hint lalu HAPUS dari database (sekali pakai, data minim)."""
    raw, ws.id_token_enc = ws.id_token_enc, None
    if not raw:
        return None
    try:
        return AESGCM(cfg.key("session")).decrypt(raw[:12], raw[12:], ws.id.encode()).decode()
    except InvalidTag:
        return None


def authenticate_session(s: Session, cfg: Settings, sid: str | None, *, touch: bool = True) -> tuple[Person, WebSession] | None:
    """touch=False untuk cek status: polling tidak boleh menahan sesi tetap hidup."""
    if not sid:
        return None
    ws = s.scalars(select(WebSession).where(WebSession.session_hash == sha256(sid))).first()
    if ws is None or ws.revoked_at is not None:
        return None
    now = utcnow()
    if now >= _aware(ws.expires_at) or now - _aware(ws.last_seen_at) > timedelta(minutes=cfg.session_idle_minutes):
        return None  # kedaluwarsa (cek waktu cukup; baris dibersihkan purge_stale)
    p = s.get(Person, ws.person_id)
    if p is None or not p.active:  # karyawan dinonaktifkan → sesi langsung tidak berlaku
        return None
    if touch and now - _aware(ws.last_seen_at) >= TOUCH_EVERY:
        ws.last_seen_at = now
    return p, ws


def deadlines(cfg: Settings, ws: WebSession) -> tuple[datetime, datetime]:
    """(habis karena idle, habis absolut). Yang lebih dulu yang berlaku."""
    return _aware(ws.last_seen_at) + timedelta(minutes=cfg.session_idle_minutes), _aware(ws.expires_at)


def revoke_session(s: Session, sid: str | None) -> WebSession | None:
    if not sid:
        return None
    ws = s.scalars(select(WebSession).where(WebSession.session_hash == sha256(sid))).first()
    if ws and ws.revoked_at is None:
        ws.revoked_at = utcnow()
    return ws


def revoke_all(s: Session, person_id: str) -> int:
    res = s.execute(update(WebSession).where(WebSession.person_id == person_id, WebSession.revoked_at.is_(None))
                    .values(revoked_at=utcnow(), id_token_enc=None))
    return res.rowcount or 0


def purge_stale(s: Session) -> dict[str, int]:
    """Bersihkan transaksi login basi & sesi yang sudah lama mati (data minim, Ps. 16)."""
    now = utcnow()
    tx = s.execute(delete(LoginTransaction).where(LoginTransaction.created_at < now - TX_TTL)).rowcount or 0
    old = now - timedelta(days=30)
    ws = s.execute(delete(WebSession).where((WebSession.expires_at < old) | (WebSession.revoked_at < old))).rowcount or 0
    return {"login_transactions": tx, "web_sessions": ws}


# --- transaksi login ------------------------------------------------------------------------------
def begin_login(s: Session, *, nonce: str, code_verifier: str, redirect_uri: str, return_to: str) -> str:
    state = secrets.token_urlsafe(32)
    s.add(LoginTransaction(state_hash=sha256(state), nonce=nonce, code_verifier=code_verifier, redirect_uri=redirect_uri, return_to=return_to))
    s.flush()
    return state


def take_login(s: Session, state: str) -> LoginTransaction:
    """Ambil & HAPUS transaksi (sekali pakai). Kedaluwarsa 10 menit."""
    tx = s.get(LoginTransaction, sha256(state))
    if tx is None:
        raise OidcError("state_mismatch", "transaksi login tidak dikenal atau sudah dipakai")
    s.delete(tx)
    s.flush()
    if utcnow() - _aware(tx.created_at) > TX_TTL:
        raise OidcError("expired", "transaksi login kedaluwarsa")
    return tx


# --- pemetaan identitas ---------------------------------------------------------------------------
def resolve_person(s: Session, cfg: Settings, claims: dict[str, Any]) -> tuple[Person, bool]:
    """(Person, baru_diikat). Urutan: (iss, sub) yang sudah terikat → email terverifikasi → tolak."""
    iss, sub = claims["iss"], str(claims["sub"])
    ident = s.scalars(select(PersonIdentity).where(PersonIdentity.issuer == iss, PersonIdentity.subject == sub)).first()
    if ident:
        p = s.get(Person, ident.person_id)
        if p is None or not p.active:
            raise OidcError("account_inactive", f"person {ident.person_id} nonaktif")
        ident.last_login_at = utcnow()
        return p, False

    email = str(claims.get(cfg.oidc_email_claim) or "").strip().lower()
    if not email:
        raise OidcError("not_registered", f"klaim {cfg.oidc_email_claim!r} kosong")
    if cfg.oidc_require_email_verified and claims.get("email_verified") is not True:
        raise OidcError("email_unverified", "email_verified bukan true")
    p = s.scalars(select(Person).where(func.lower(Person.email) == email)).first()
    if p is None:
        raise OidcError("not_registered", "email tidak ada di direktori")
    if not p.active:
        raise OidcError("account_inactive", f"person {p.id} nonaktif")
    # Cegah pengambilalihan: Person yang sudah terikat ke akun lain di IdP yang sama tidak bisa diikat ulang lewat email.
    other = s.scalars(select(PersonIdentity).where(PersonIdentity.person_id == p.id, PersonIdentity.issuer == iss)).first()
    if other:
        raise OidcError("identity_conflict", f"person {p.id} sudah terikat ke subject lain")
    s.add(PersonIdentity(person_id=p.id, issuer=iss, subject=sub, last_login_at=utcnow()))
    s.flush()
    return p, True
