"""SSO/OIDC (D-008): alur BFF, sesi cookie, CSRF, dan penolakan token yang dimanipulasi."""
import sys
import time
from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "devtools"))
from dev_idp import DevIdP  # noqa: E402

from mindminutes_engine.auth.oidc import OidcProvider, set_provider  # noqa: E402
from mindminutes_engine.config import Settings, get_settings, override_settings  # noqa: E402
from mindminutes_engine.db import SessionLocal, session_scope  # noqa: E402
from mindminutes_engine.models import AuditEvent, Person, WebSession  # noqa: E402

ISS = "https://idp.test/realms/mm"
ORIGIN = "http://testserver"
CSRF = {"X-Requested-With": "mindminutes", "Origin": ORIGIN}


@pytest.fixture()
def sso(env, monkeypatch):
    monkeypatch.setenv("MM_OIDC_ISSUER", ISS)
    monkeypatch.setenv("MM_OIDC_CLIENT_ID", "mindminutes-web")
    monkeypatch.setenv("MM_OIDC_CLIENT_SECRET", "dev-secret")
    monkeypatch.setenv("MM_WEB_ORIGINS", f"{ORIGIN},http://localhost:5174")
    monkeypatch.setenv("MM_COOKIE_SECURE", "0")  # TestClient memakai http://; atribut Secure diuji terpisah
    override_settings(Settings())
    idp = DevIdP(issuer=ISS, redirect_uris=[f"{ORIGIN}/auth/callback"])
    set_provider(OidcProvider(get_settings(), http=httpx.Client(transport=idp.transport())))
    from mindminutes_engine.api import create_app
    from mindminutes_engine.seed import seed_review_sample
    with session_scope() as s:
        seed_review_sample(s)
    yield {"idp": idp, "app": create_app()}
    set_provider(None)


def start(c: TestClient, return_to: str = "/#/privasi") -> dict[str, str]:
    r = c.get("/auth/login", params={"return_to": return_to})
    assert r.status_code == 303
    q = {k: v[0] for k, v in parse_qs(urlsplit(r.headers["location"]).query).items()}
    return q


def finish(c: TestClient, url: str):
    u = urlsplit(url)
    return c.get(f"{u.path}?{u.query}")


def login(sso, user: str, return_to: str = "/#/privasi") -> tuple[TestClient, httpx.Response]:
    c = TestClient(sso["app"], follow_redirects=False)
    q = start(c, return_to)
    return c, finish(c, sso["idp"].approve(q, user))


def actions(name: str) -> list[dict]:
    s = SessionLocal()
    try:
        return [e.detail for e in s.scalars(select(AuditEvent).where(AuditEvent.action == name))]
    finally:
        s.close()


def test_authorize_request_uses_pkce_state_nonce(sso):
    c = TestClient(sso["app"], follow_redirects=False)
    r = c.get("/auth/login")
    q = parse_qs(urlsplit(r.headers["location"]).query)
    assert r.headers["location"].startswith(f"{ISS}/authorize?")
    assert q["code_challenge_method"] == ["S256"] and len(q["code_challenge"][0]) >= 43
    assert len(q["state"][0]) >= 40 and len(q["nonce"][0]) >= 30
    assert q["redirect_uri"] == [f"{ORIGIN}/auth/callback"] and "openid" in q["scope"][0].split()
    assert "mm_oidc_tx" in r.headers["set-cookie"] and "HttpOnly" in r.headers["set-cookie"]
    cfg = c.get("/auth/config").json()
    assert cfg["oidc"] is True and cfg["password"] is True  # token PoC: lihat test_user_tokens_off_by_default


def test_login_binds_identity_once_then_logout(sso):
    c, r = login(sso, "rina")
    assert r.status_code == 303 and r.headers["location"] == f"{ORIGIN}/#/privasi"
    assert c.get("/v1/review/me").json()["displayName"] == "Rina Wulandari"
    assert len(actions("auth.identity_bound")) == 1 and actions("auth.login") == [{"method": "oidc"}]
    c2, _ = login(sso, "rina")  # login kedua: dicocokkan lewat iss+sub, tidak mengikat ulang
    assert c2.get("/v1/review/me").status_code == 200 and len(actions("auth.identity_bound")) == 1

    # ID token disimpan TERENKRIPSI (bukan teks biasa) hanya untuk id_token_hint saat logout
    with session_scope() as s:
        raw = [w.id_token_enc for w in s.scalars(select(WebSession))]
    assert all(r and b"eyJ" not in r and len(r) > 100 for r in raw)

    out = c.post("/auth/logout", headers=CSRF)
    assert out.status_code == 200
    url = out.json()["logoutUrl"]
    assert url.startswith(f"{ISS}/logout?") and "client_id=mindminutes-web" in url and "post_logout_redirect_uri=http%3A%2F%2Ftestserver%2F" in url
    hint = parse_qs(urlsplit(url).query)["id_token_hint"][0]
    import jwt as pyjwt
    claims = pyjwt.decode(hint, options={"verify_signature": False})
    assert claims["sub"] == "sub-rina-7f3a" and claims["aud"] == "mindminutes-web"  # sesi SSO di IdP ikut diakhiri tanpa konfirmasi
    assert c.get("/v1/review/me").status_code == 401   # sesi ini dicabut
    assert c2.get("/v1/review/me").status_code == 200  # sesi lain tetap
    with session_scope() as s:
        revoked = s.scalars(select(WebSession).where(WebSession.revoked_at.is_not(None))).one()
        assert revoked.id_token_enc is None              # dihapus setelah dipakai


def test_session_cookie_flags_in_secure_mode(sso, monkeypatch):
    monkeypatch.setenv("MM_COOKIE_SECURE", "1")
    monkeypatch.setenv("MM_WEB_ORIGINS", "https://testserver")
    override_settings(Settings())
    set_provider(OidcProvider(get_settings(), http=httpx.Client(transport=sso["idp"].transport())))
    c = TestClient(sso["app"], base_url="https://testserver", follow_redirects=False)  # cookie Secure hanya lewat HTTPS
    r = finish(c, sso["idp"].approve(start(c), "rina"))
    assert r.headers["location"] == "https://testserver/#/privasi"
    cookie = next(h for h in r.headers.get_list("set-cookie") if h.startswith("__Host-mm_session="))
    low = cookie.lower()
    assert "httponly" in low and "secure" in low and "samesite=strict" in low and "path=/" in low and "domain" not in low


def test_csrf_required_for_cookie_writes(sso):
    c, _ = login(sso, "rina")
    seg = "/v1/review/segments/tidak-ada"
    assert c.patch(seg, json={"text": "x"}).status_code == 403
    assert c.patch(seg, json={"text": "x"}, headers={"X-Requested-With": "mindminutes", "Origin": "https://evil.example"}).status_code == 403
    assert c.patch(seg, json={"text": "x"}, headers={"Origin": ORIGIN}).status_code == 403
    assert c.patch(seg, json={"text": "x"}, headers=CSRF).status_code == 404  # lolos auth+CSRF, segmen memang tidak ada
    assert c.get("/v1/privacy").status_code == 200                            # GET tidak butuh header CSRF


@pytest.mark.parametrize("user,code", [("luar", "not_registered"), ("belum-verifikasi", "email_unverified")])
def test_unknown_or_unverified_accounts_rejected(sso, user, code):
    c, r = login(sso, user)
    assert r.headers["location"] == f"{ORIGIN}/?login_error={code}"
    assert "mm_session" not in r.headers.get("set-cookie", "")
    assert c.get("/v1/review/me").status_code == 401
    assert actions("auth.login_failed") == [{"reason": code}]


@pytest.mark.parametrize("tamper", [
    {"aud": "aplikasi-lain"}, {"nonce": "nonce-palsu"}, {"iss": "https://evil.example"},
    {"exp": int(time.time()) - 3600, "iat": int(time.time()) - 7200}, {"_alg": "HS256"}, {"_alg": "none"}, {"_kid": "kunci-asing"},
    {"azp": "aplikasi-lain"},
], ids=["aud", "nonce", "iss", "expired", "hs256", "alg-none", "kid", "azp"])
def test_tampered_id_tokens_rejected(sso, tamper):
    sso["idp"].tamper.update(tamper)
    c, r = login(sso, "rina")
    assert r.headers["location"] == f"{ORIGIN}/?login_error=invalid_token"
    assert c.get("/v1/review/me").status_code == 401


def test_state_mismatch_replay_and_idp_error(sso):
    idp = sso["idp"]
    c = TestClient(sso["app"], follow_redirects=False)
    q = start(c)
    attacker = TestClient(sso["app"], follow_redirects=False)  # login-CSRF: browser lain tanpa cookie transaksi
    assert finish(attacker, idp.approve(q, "rina")).headers["location"].endswith("login_error=state_mismatch")

    c = TestClient(sso["app"], follow_redirects=False)
    q = start(c)
    cb = idp.approve(q, "rina")
    assert finish(c, cb).status_code == 303 and c.get("/v1/review/me").status_code == 200
    c.cookies.set("mm_oidc_tx", q["state"], path="/auth")
    assert finish(c, cb).headers["location"].endswith("login_error=state_mismatch")  # transaksi sekali pakai

    c = TestClient(sso["app"], follow_redirects=False)
    q = start(c)
    r = c.get("/auth/callback", params={"error": "access_denied", "state": q["state"]})
    assert r.headers["location"].endswith("login_error=idp_error")


def test_open_redirect_and_host_injection_blocked(sso):
    for bad in ("https://evil.example/x", "//evil.example", "/\\evil.example"):
        _, r = login(sso, "rina", return_to=bad)
        assert r.headers["location"] == f"{ORIGIN}/"
    c = TestClient(sso["app"], follow_redirects=False)
    r = c.get("/auth/login", headers={"host": "evil.example"})
    assert parse_qs(urlsplit(r.headers["location"]).query)["redirect_uri"] == [f"{ORIGIN}/auth/callback"]
    r = c.get("/auth/login", headers={"host": "localhost:5174"})
    assert parse_qs(urlsplit(r.headers["location"]).query)["redirect_uri"] == ["http://localhost:5174/auth/callback"]


def test_issuer_mismatch_in_metadata_rejected(sso):
    bad = DevIdP(issuer="https://idp-lain.test")  # metadata mengklaim issuer lain (mix-up)
    set_provider(OidcProvider(get_settings(), http=httpx.Client(transport=bad.transport())))
    r = TestClient(sso["app"], follow_redirects=False).get("/auth/login")
    assert r.headers["location"].endswith("login_error=idp_misconfigured")


def test_identity_conflict_blocks_takeover_by_email(sso):
    login(sso, "rina")
    sso["idp"].users["rina-palsu"] = {"sub": "sub-lain-0000", "name": "Rina?", "email": "rina@mindminutes.example", "email_verified": True}
    c, r = login(sso, "rina-palsu")
    assert r.headers["location"].endswith("login_error=identity_conflict")


def test_idle_absolute_expiry_and_deactivation(sso):
    c, _ = login(sso, "rina")
    with session_scope() as s:
        ws = s.scalars(select(WebSession)).one()
        ws.last_seen_at = ws.last_seen_at - timedelta(minutes=61)
    assert c.get("/v1/review/me").status_code == 401
    c, _ = login(sso, "rina")
    with session_scope() as s:
        ws = s.scalars(select(WebSession).order_by(WebSession.created_at.desc())).first()
        ws.expires_at = ws.created_at - timedelta(seconds=1)
    assert c.get("/v1/review/me").status_code == 401
    c, _ = login(sso, "rina")
    with session_scope() as s:
        s.get(Person, "u-rina").active = False
    assert c.get("/v1/review/me").status_code == 401


def test_user_tokens_off_by_default(sso, monkeypatch):
    monkeypatch.delenv("MM_ALLOW_USER_TOKENS")
    override_settings(Settings())
    from mindminutes_engine.security import issue_user_token
    with session_scope() as s:
        tok = issue_user_token(s, "u-rina")[1]
    c = TestClient(sso["app"])
    assert c.get("/v1/review/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401
    monkeypatch.setenv("MM_ALLOW_USER_TOKENS", "1")
    override_settings(Settings())
    assert c.get("/v1/review/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 200


def test_revoke_sessions_cli(sso):
    from mindminutes_engine.cli import main
    c, _ = login(sso, "rina")
    assert main(["revoke-sessions", "--person", "u-rina"]) == 0
    assert c.get("/v1/review/me").status_code == 401
    with session_scope() as s:
        assert all(w.id_token_enc is None for w in s.scalars(select(WebSession)))


def test_tampered_encrypted_id_token_gives_no_hint(sso):
    c, _ = login(sso, "rina")
    with session_scope() as s:
        w = s.scalars(select(WebSession)).one()
        w.id_token_enc = w.id_token_enc[:-1] + bytes([w.id_token_enc[-1] ^ 1])  # GCM menolak data yang diubah
    url = c.post("/auth/logout", headers=CSRF).json()["logoutUrl"]
    assert "id_token_hint" not in url and "client_id=mindminutes-web" in url
