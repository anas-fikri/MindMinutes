"""Masuk/daftar dengan email kantor + batasan domain (D-009). SSO (api/auth.py) tetap tersedia sebagai opsi.

Kontrol (OWASP Authentication & Forgot Password Cheat Sheet, NIST SP 800-63B):
- domain email dicocokkan persis dengan daftar admin; kepemilikan email dibuktikan dengan kode 6 digit;
- anti-enumerasi: "kode dikirim" & "email atau sandi salah" sama apa pun keadaan akun; waktu respons disamakan;
- kunci akun 15 menit setelah 5 kali gagal; reset sandi mencabut semua sesi;
- CSRF: semua POST di sini wajib header X-Requested-With + Origin dari MM_WEB_ORIGINS (mencegah login-CSRF).
"""
from __future__ import annotations

import hashlib
import secrets

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import audit, mailer
from ..auth.emailauth import (
    AuthError, check_code, credential, domain_allowed, domain_of, is_locked, issue_code, normalize_email, person_by_email,
    register_lock, registration_policy, seed_from_env,
)
from ..auth.passwords import dummy_verify, hash_password, password_problem, verify_password
from ..auth.sessions import create_session, revoke_all
from ..config import get_settings
from ..models import PasswordCredential, Person, utcnow
from .auth import _csrf_ok, _set_session_cookie, actor
from .deps import get_db

router = APIRouter(prefix="/auth")
GENERIC_SENT = "Jika email ini bisa dipakai, kode sudah dikirim. Periksa kotak masuk (dan folder spam)."


class EmailIn(BaseModel):
    email: str = Field(max_length=320)


class RegisterIn(BaseModel):
    email: str = Field(max_length=320)
    code: str = Field(max_length=12)
    display_name: str = Field(alias="displayName", min_length=2, max_length=100)
    password: str = Field(max_length=200)


class LoginIn(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=200)


class ResetIn(BaseModel):
    email: str = Field(max_length=320)
    code: str = Field(max_length=12)
    password: str = Field(max_length=200)


def _err(reason: str, status: int) -> JSONResponse:
    return JSONResponse({"reason": reason, "detail": reason}, status_code=status)


def _email_ref(email: str) -> str:
    """Rujukan audit tanpa menyimpan email mentah (data minim)."""
    return f"email:{hashlib.sha256(email.encode()).hexdigest()[:16]}"


def _guard(request: Request) -> JSONResponse | None:
    return None if _csrf_ok(get_settings(), request) else _err("csrf", 403)


def _send(to: str, subject: str, body: str) -> None:
    mailer.send(to, subject, body)


@router.post("/register/start", status_code=202)
def register_start(body: EmailIn, request: Request, s: Session = Depends(get_db)):
    if (bad := _guard(request)) is not None:
        return bad
    cfg = get_settings()
    seed_from_env(s, cfg)
    try:
        email = normalize_email(body.email)
    except AuthError as e:
        return _err(e.reason, e.status)
    policy = registration_policy(s, cfg)
    if policy == "off":
        return _err("registration_closed", 403)
    if not domain_allowed(s, email):  # gerbang domain diumumkan terbuka (bukan rahasia)
        return _err("domain_not_allowed", 422)
    p = person_by_email(s, email)
    try:
        if p and credential(s, p.id):
            _send(email, "Permintaan pendaftaran MindMinutes",
                  "Ada permintaan pendaftaran dengan email ini, padahal Anda sudah punya akun MindMinutes.\n\n"
                  "Bila lupa kata sandi, pilih \"Lupa kata sandi\" di halaman masuk. Bila bukan Anda, abaikan email ini.\n")
        elif p is None and policy == "directory":
            pass  # bukan anggota direktori: diam (respons tetap sama)
        elif p is not None and not p.active:
            pass
        else:
            code = issue_code(s, cfg, email, "register")
            if code:
                _send(email, f"Kode verifikasi MindMinutes: {code}",
                      f"Kode verifikasi MindMinutes Anda: {code}\n\nBerlaku 15 menit. Jangan berikan kode ini kepada siapa pun.\n"
                      "Bila Anda tidak sedang mendaftar, abaikan email ini. Akun tidak dibuat tanpa kode ini.\n")
                audit.record(s, "anonymous", "auth.code_sent", _email_ref(email), purpose="register")
    except mailer.MailError:
        return _err("mail_failed", 503)
    return {"status": "sent", "message": GENERIC_SENT}


@router.post("/register/complete")
def register_complete(body: RegisterIn, request: Request, s: Session = Depends(get_db)):
    if (bad := _guard(request)) is not None:
        return bad
    cfg = get_settings()
    try:
        email = normalize_email(body.email)
        policy = registration_policy(s, cfg)
        if policy == "off":
            raise AuthError("registration_closed", 403)
        if not domain_allowed(s, email):
            raise AuthError("domain_not_allowed", 422)
        if (prob := password_problem(body.password, email)) is not None:
            raise AuthError(f"password_{prob}", 422)  # dicek sebelum kode: sandi lemah tidak menghabiskan kode
        check_code(s, cfg, email, "register", body.code.strip())
        p = person_by_email(s, email)
        if p and credential(s, p.id):
            raise AuthError("code_invalid")  # akun sudah ada: kode tidak pernah diterbitkan untuknya
        if p is None and policy == "directory":
            raise AuthError("code_invalid")
        if p is not None and not p.active:
            raise AuthError("code_invalid")
    except AuthError as e:
        return _err(e.reason, e.status)  # commit tetap jalan (percobaan kode tercatat)
    binding = "directory" if p else "new"
    if p is None:
        p = Person(id=f"u-{secrets.token_hex(6)}", display_name=body.display_name.strip(), email=email, active=True)
        s.add(p)
        s.flush()
    s.add(PasswordCredential(person_id=p.id, password_hash=hash_password(body.password, cfg.scrypt_log_n)))
    audit.record(s, actor(p), "auth.registered", f"person:{p.id}", binding=binding)
    ws, sid = create_session(s, cfg, p.id, method="password")
    audit.record(s, actor(p), "auth.login", f"session:{ws.id}", method="password")
    resp = JSONResponse({"personId": p.id, "displayName": p.display_name}, status_code=201)
    _set_session_cookie(resp, cfg, sid)
    return resp


@router.post("/login")
def login_password(body: LoginIn, request: Request, s: Session = Depends(get_db)):
    if (bad := _guard(request)) is not None:
        return bad
    cfg = get_settings()
    try:
        email = normalize_email(body.email)
    except AuthError:
        dummy_verify(cfg.scrypt_log_n)
        return _err("bad_credentials", 401)
    p = person_by_email(s, email)
    cred = credential(s, p.id) if p else None
    if cred is None:
        dummy_verify(cfg.scrypt_log_n)  # waktu respons sama dengan akun yang ada
        audit.record(s, "anonymous", "auth.login_failed", _email_ref(email), reason="bad_credentials", method="password")
        return _err("bad_credentials", 401)
    if is_locked(cred):
        audit.record(s, "anonymous", "auth.login_failed", f"person:{p.id}", reason="locked", method="password")
        return _err("locked", 429)
    if not verify_password(body.password, cred.password_hash):
        locked = register_lock(cred)
        audit.record(s, "anonymous", "auth.login_failed", f"person:{p.id}", reason="bad_credentials", method="password")
        if locked:
            audit.record(s, "system:auth", "auth.locked", f"person:{p.id}", minutes=15)
        return _err("bad_credentials", 401)
    cred.failed_count = 0
    # Sandi benar: baru sekarang alasan lain boleh disebut (tanpa membocorkan keberadaan akun ke penebak)
    if not p.active:
        return _err("account_inactive", 403)
    if not domain_allowed(s, email):
        audit.record(s, actor(p), "auth.login_failed", f"person:{p.id}", reason="domain_not_allowed", method="password")
        return _err("domain_not_allowed", 403)
    ws, sid = create_session(s, cfg, p.id, method="password")
    audit.record(s, actor(p), "auth.login", f"session:{ws.id}", method="password")
    resp = JSONResponse({"personId": p.id, "displayName": p.display_name})
    _set_session_cookie(resp, cfg, sid)
    return resp


@router.post("/password/forgot", status_code=202)
def forgot(body: EmailIn, request: Request, s: Session = Depends(get_db)):
    if (bad := _guard(request)) is not None:
        return bad
    cfg = get_settings()
    try:
        email = normalize_email(body.email)
    except AuthError as e:
        return _err(e.reason, e.status)
    p = person_by_email(s, email)
    if p and p.active and credential(s, p.id) and domain_allowed(s, email):
        code = issue_code(s, cfg, email, "reset")
        if code:
            try:
                _send(email, f"Kode atur ulang kata sandi MindMinutes: {code}",
                      f"Kode untuk mengatur ulang kata sandi MindMinutes: {code}\n\nBerlaku 15 menit. Semua sesi Anda akan keluar setelah sandi diganti.\n"
                      "Bila bukan Anda yang meminta, abaikan email ini. Kata sandi tidak berubah tanpa kode ini.\n")
            except mailer.MailError:
                return _err("mail_failed", 503)
            audit.record(s, "anonymous", "auth.code_sent", f"person:{p.id}", purpose="reset")
    return {"status": "sent", "message": GENERIC_SENT}


@router.post("/password/reset", status_code=204)
def reset(body: ResetIn, request: Request, s: Session = Depends(get_db)):
    if (bad := _guard(request)) is not None:
        return bad
    cfg = get_settings()
    try:
        email = normalize_email(body.email)
        if (prob := password_problem(body.password, email)) is not None:
            raise AuthError(f"password_{prob}", 422)
        check_code(s, cfg, email, "reset", body.code.strip())
        p = person_by_email(s, email)
        cred = credential(s, p.id) if p else None
        if cred is None:
            raise AuthError("code_invalid")
    except AuthError as e:
        return _err(e.reason, e.status)
    cred.password_hash, cred.updated_at = hash_password(body.password, cfg.scrypt_log_n), utcnow()
    cred.failed_count, cred.locked_until = 0, None
    n = revoke_all(s, p.id)
    audit.record(s, actor(p), "auth.password_reset", f"person:{p.id}", sessions_revoked=n)
    return Response(status_code=204)
