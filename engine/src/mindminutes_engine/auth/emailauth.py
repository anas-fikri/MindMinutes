"""Masuk/daftar dengan email + batasan domain (D-009).

- Domain dicocokkan PERSIS dengan daftar di database (dikelola admin). Subdomain harus didaftarkan sendiri.
- Kebijakan pendaftaran: open (siapa pun di domain diizinkan) | directory (hanya email yang sudah ada di direktori) | off.
- Kode verifikasi 6 digit: HMAC di database, berlaku 15 menit, maks 5 percobaan, maks 3 kode per 15 menit per email.
- Anti-enumerasi: pemanggil memberi respons yang sama apa pun keadaan akunnya.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import AllowedDomain, AppSetting, EmailCode, PasswordCredential, Person, utcnow

EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@([A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+)$")
DOMAIN_RE = re.compile(r"^(?=.{1,253}$)[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$")
CODE_TTL = timedelta(minutes=15)
MAX_ATTEMPTS = 5
MAX_CODES_PER_WINDOW = 3
LOCK_AFTER = 5
LOCK_FOR = timedelta(minutes=15)


class AuthError(Exception):
    def __init__(self, reason: str, status: int = 400):
        super().__init__(reason)
        self.reason, self.status = reason, status


def _aware(d):
    return d if d is None or d.tzinfo else d.replace(tzinfo=timezone.utc)


def normalize_email(raw: str) -> str:
    e = (raw or "").strip().lower()
    if len(e) > 254 or not EMAIL_RE.match(e):
        raise AuthError("invalid_email", 422)
    return e


def domain_of(email: str) -> str:
    return email.rsplit("@", 1)[1]


def allowed_domains(s: Session) -> list[str]:
    return sorted(d.domain for d in s.scalars(select(AllowedDomain)))


def domain_allowed(s: Session, email: str) -> bool:
    return s.get(AllowedDomain, domain_of(email)) is not None


def registration_policy(s: Session, cfg: Settings) -> str:
    st = s.get(AppSetting, "registration")
    return (st.value or {}).get("policy", cfg.registration) if st else cfg.registration


def seed_from_env(s: Session, cfg: Settings) -> None:
    """Nilai awal dari env (sekali, bila tabel domain masih kosong)."""
    if cfg.allowed_email_domains and not allowed_domains(s):
        for d in cfg.allowed_email_domains:
            if DOMAIN_RE.match(d):
                s.add(AllowedDomain(domain=d, added_by="env"))
        s.flush()


def person_by_email(s: Session, email: str) -> Person | None:
    return s.scalars(select(Person).where(func.lower(Person.email) == email)).first()


def _hash_code(cfg: Settings, purpose: str, email: str, code: str) -> str:
    return hmac.new(cfg.key("session"), f"code|{purpose}|{email}|{code}".encode(), hashlib.sha256).hexdigest()


def issue_code(s: Session, cfg: Settings, email: str, purpose: str) -> str | None:
    """Kode baru, atau None bila batas kiriman tercapai (pemanggil tetap memberi respons umum)."""
    since = utcnow() - CODE_TTL
    recent = s.scalar(select(func.count()).select_from(EmailCode)
                      .where(EmailCode.email == email, EmailCode.purpose == purpose, EmailCode.created_at >= since)) or 0
    if recent >= MAX_CODES_PER_WINDOW:
        return None
    code = f"{secrets.randbelow(10 ** 6):06d}"
    now = utcnow()
    s.add(EmailCode(email=email, purpose=purpose, code_hash=_hash_code(cfg, purpose, email, code), created_at=now, expires_at=now + CODE_TTL))
    s.flush()
    return code


def check_code(s: Session, cfg: Settings, email: str, purpose: str, code: str) -> None:
    """Valid → kode ditandai terpakai. Gagal → percobaan bertambah (pemanggil WAJIB commit, bukan rollback)."""
    rec = s.scalars(select(EmailCode).where(EmailCode.email == email, EmailCode.purpose == purpose, EmailCode.used_at.is_(None))
                    .order_by(EmailCode.created_at.desc()).limit(1)).first()
    if rec is None or utcnow() > _aware(rec.expires_at) or rec.attempts >= MAX_ATTEMPTS:
        raise AuthError("code_invalid")
    if not re.fullmatch(r"\d{6}", code or "") or not hmac.compare_digest(rec.code_hash, _hash_code(cfg, purpose, email, code)):
        rec.attempts += 1
        raise AuthError("code_invalid")
    rec.used_at = utcnow()


def credential(s: Session, person_id: str) -> PasswordCredential | None:
    return s.get(PasswordCredential, person_id)


def register_lock(cred: PasswordCredential) -> bool:
    """Catat kegagalan; True bila akun baru saja dikunci."""
    cred.failed_count += 1
    if cred.failed_count >= LOCK_AFTER:
        cred.failed_count, cred.locked_until = 0, utcnow() + LOCK_FOR
        return True
    return False


def is_locked(cred: PasswordCredential) -> bool:
    return bool(cred.locked_until and utcnow() < _aware(cred.locked_until))
