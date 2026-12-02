"""Login pengguna (D-008): SSO/OIDC dengan pola BFF + sesi cookie HttpOnly.

Alur: GET /auth/login → IdP → GET /auth/callback → cookie sesi → kembali ke aplikasi.
Aplikasi web dan API WAJIB satu origin (reverse proxy), sehingga cookie bisa SameSite=Strict tanpa CORS kredensial.

CSRF (OWASP CSRF Cheat Sheet): request yang mengubah data dengan cookie sesi harus membawa
`X-Requested-With: mindminutes` dan `Origin` yang ada di MM_WEB_ORIGINS. Token Bearer tidak perlu (tidak ikut otomatis).
"""
from __future__ import annotations

import secrets
from urllib.parse import urlencode, urlsplit

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from .. import audit
from ..auth.oidc import OidcError, get_provider, new_pkce
from ..auth.sessions import authenticate_session, begin_login, create_session, deadlines, resolve_person, revoke_session, take_id_token, take_login
from ..config import Settings, get_settings
from ..models import Person, utcnow
from ..security import authenticate_user
from .deps import get_db

router = APIRouter()

TX_COOKIE = "mm_oidc_tx"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
CSRF_HEADER = "x-requested-with"
CSRF_VALUE = "mindminutes"


# --- utilitas ---------------------------------------------------------------------------------------
def _web_origin(cfg: Settings, request: Request) -> str:
    """Origin aplikasi untuk redirect_uri. Hanya dari daftar MM_WEB_ORIGINS (bukan dari header mentah → anti host-injection)."""
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    for o in cfg.web_origins:
        if urlsplit(o).netloc == host:
            return o
    return cfg.web_origins[0]


def _safe_return(path: str | None) -> str:
    """Cegah open redirect: hanya path relatif di origin sendiri."""
    if not path or not path.startswith("/") or path.startswith("//") or "\\" in path or "\n" in path or "\r" in path:
        return "/"
    return path[:500]


def _set_session_cookie(resp, cfg: Settings, sid: str) -> None:
    resp.set_cookie(cfg.session_cookie, sid, max_age=cfg.session_max_hours * 3600, path="/", secure=cfg.cookie_secure,
                    httponly=True, samesite="strict")


def _clear_session_cookie(resp, cfg: Settings) -> None:
    resp.delete_cookie(cfg.session_cookie, path="/", secure=cfg.cookie_secure, httponly=True, samesite="strict")


def _login_error(origin: str, code: str) -> RedirectResponse:
    resp = RedirectResponse(f"{origin}/?{urlencode({'login_error': code})}", status_code=303)
    resp.delete_cookie(TX_COOKIE, path="/auth")
    return resp


def _csrf_ok(cfg: Settings, request: Request) -> bool:
    origin = (request.headers.get("origin") or "").rstrip("/")
    return request.headers.get(CSRF_HEADER, "").lower() == CSRF_VALUE and origin in cfg.web_origins


# --- dependensi: siapa pengguna ini ---------------------------------------------------------------------
def current_user(request: Request, authorization: str | None = Header(default=None), s: Session = Depends(get_db)) -> Person:
    cfg = get_settings()
    found = authenticate_session(s, cfg, request.cookies.get(cfg.session_cookie))
    if found:
        if request.method not in SAFE_METHODS and not _csrf_ok(cfg, request):
            raise HTTPException(403, "permintaan ditolak (CSRF): origin/header tidak sah")
        request.state.session_id = found[1].id
        return found[0]
    token = authorization[7:] if authorization and authorization.lower().startswith("bearer ") else None
    if token and cfg.allow_user_tokens:
        p = authenticate_user(s, token)
        if p is not None:
            return p
    raise HTTPException(401, "perlu login")


def actor(u: Person) -> str:
    return f"person:{u.id}"


# --- endpoint -----------------------------------------------------------------------------------------
@router.get("/auth/config")
def auth_config(s: Session = Depends(get_db)):
    """Publik: cara masuk yang tersedia. Daftar domain ditampilkan sebagai petunjuk di formulir daftar (bukan rahasia)."""
    from ..auth.emailauth import allowed_domains, registration_policy, seed_from_env
    cfg = get_settings()
    seed_from_env(s, cfg)
    return {"oidc": cfg.oidc_enabled, "userTokens": cfg.allow_user_tokens, "password": True,
            "registration": registration_policy(s, cfg), "domains": allowed_domains(s)}


@router.get("/auth/login")
def login(request: Request, return_to: str | None = None, s: Session = Depends(get_db)):
    cfg = get_settings()
    if not cfg.oidc_enabled:
        raise HTTPException(404, "SSO belum dikonfigurasi (MM_OIDC_ISSUER)")
    origin = _web_origin(cfg, request)
    redirect_uri = f"{origin}/auth/callback"
    nonce = secrets.token_urlsafe(24)
    verifier, challenge = new_pkce()
    try:
        state = begin_login(s, nonce=nonce, code_verifier=verifier, redirect_uri=redirect_uri, return_to=_safe_return(return_to))
        url = get_provider(cfg).authorization_url(state=state, nonce=nonce, code_challenge=challenge, redirect_uri=redirect_uri)
    except OidcError as e:
        s.rollback()
        return _login_error(origin, e.code)
    resp = RedirectResponse(url, status_code=303)
    # Mengikat transaksi ke browser ini (anti login-CSRF). Lax: harus ikut pada navigasi balik dari IdP.
    resp.set_cookie(TX_COOKIE, state, max_age=600, path="/auth", secure=cfg.cookie_secure, httponly=True, samesite="lax")
    return resp


@router.get("/auth/callback")
def callback(request: Request, state: str | None = None, code: str | None = None, error: str | None = None,
             s: Session = Depends(get_db)):
    cfg = get_settings()
    origin = _web_origin(cfg, request)
    if not cfg.oidc_enabled:
        raise HTTPException(404, "SSO belum dikonfigurasi")
    try:
        if error:
            raise OidcError("idp_error", error[:100])
        cookie_state = request.cookies.get(TX_COOKIE) or ""
        if not state or not code or not secrets.compare_digest(cookie_state, state):
            raise OidcError("state_mismatch", "state kosong atau tidak cocok dengan cookie transaksi")
        tx = take_login(s, state)
        provider = get_provider(cfg)
        tokens = provider.exchange_code(code=code, code_verifier=tx.code_verifier, redirect_uri=tx.redirect_uri)
        claims = provider.validate_id_token(tokens["id_token"], nonce=tx.nonce)
        person, bound = resolve_person(s, cfg, claims)
    except OidcError as e:
        # Commit tetap jalan (transaksi login terhapus = tidak bisa diulang). Tanpa email/klaim di audit (data minim).
        audit.record(s, "anonymous", "auth.login_failed", "auth:oidc", reason=e.code)
        return _login_error(origin, e.code)
    if bound:
        audit.record(s, actor(person), "auth.identity_bound", f"person:{person.id}", issuer=claims["iss"])
    ws, sid = create_session(s, cfg, person.id, id_token=tokens["id_token"])
    audit.record(s, actor(person), "auth.login", f"session:{ws.id}", method="oidc")
    resp = RedirectResponse(f"{origin}{tx.return_to}", status_code=303)
    resp.delete_cookie(TX_COOKIE, path="/auth")
    _set_session_cookie(resp, cfg, sid)
    return resp


def _session_status(cfg: Settings, ws) -> dict:
    idle, absolute = deadlines(cfg, ws)
    now = utcnow()
    # Sisa detik dihitung di server: jam klien bisa meleset, jadi UI tidak membandingkan stempel waktu dengan jamnya sendiri.
    return {"idleExpiresAt": idle.isoformat(), "absoluteExpiresAt": absolute.isoformat(), "idleMinutes": cfg.session_idle_minutes,
            "idleRemainingS": max(0, int((idle - now).total_seconds())), "absoluteRemainingS": max(0, int((absolute - now).total_seconds()))}


def _no_session(cfg: Settings, sid: str | None) -> JSONResponse:
    reason = "session_expired" if sid else "no_session"
    resp = JSONResponse({"reason": reason, "detail": reason}, status_code=401)
    if sid:
        _clear_session_cookie(resp, cfg)  # cookie basi dibuang: berikutnya "no_session" (mis. mode token PoC tidak ikut "habis")
    return resp


@router.get("/auth/session")
def session_status(request: Request, s: Session = Depends(get_db)):
    """Kapan sesi cookie habis. Tidak memperpanjang sesi."""
    cfg = get_settings()
    sid = request.cookies.get(cfg.session_cookie)
    found = authenticate_session(s, cfg, sid, touch=False)
    if not found:
        return _no_session(cfg, sid)
    return _session_status(cfg, found[1])


@router.post("/auth/session/extend")
def session_extend(request: Request, s: Session = Depends(get_db)):
    """'Tetap masuk': atur ulang batas idle. Batas absolut tidak bisa diperpanjang (wajib masuk ulang)."""
    cfg = get_settings()
    sid = request.cookies.get(cfg.session_cookie)
    found = authenticate_session(s, cfg, sid, touch=False)
    if not found:
        return _no_session(cfg, sid)
    if not _csrf_ok(cfg, request):
        raise HTTPException(403, "permintaan ditolak (CSRF)")
    found[1].last_seen_at = utcnow()
    return _session_status(cfg, found[1])


@router.post("/auth/logout")
def logout(request: Request, s: Session = Depends(get_db)):
    cfg = get_settings()
    sid = request.cookies.get(cfg.session_cookie)
    if sid and not _csrf_ok(cfg, request):
        raise HTTPException(403, "permintaan ditolak (CSRF)")
    ws = revoke_session(s, sid)
    if ws:
        audit.record(s, f"person:{ws.person_id}", "auth.logout", f"session:{ws.id}")
    origin = _web_origin(cfg, request)
    hint = take_id_token(cfg, ws) if ws else None
    url = get_provider(cfg).end_session_url(f"{origin}/", id_token_hint=hint) if cfg.oidc_enabled and ws and ws.method == "oidc" else None
    resp = JSONResponse({"logoutUrl": url})
    _clear_session_cookie(resp, cfg)
    return resp
