"""Masuk/daftar dengan email + batasan domain (D-009)."""
import re
from datetime import timedelta
from email import message_from_bytes

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from mindminutes_engine.cli import main as cli
from mindminutes_engine.db import SessionLocal, session_scope
from mindminutes_engine.models import AuditEvent, EmailCode, PasswordCredential, Person

ORIGIN = "http://localhost:5174"
H = {"X-Requested-With": "mindminutes", "Origin": ORIGIN}
PW = "kopi-tubruk-rapat-pagi"


@pytest.fixture()
def web(env):
    from mindminutes_engine.api import create_app
    app = create_app()

    def client():
        return TestClient(app, base_url="https://localhost:5174")  # httpx hanya kirim cookie Secure lewat https
    client.outbox = env["data"] / "outbox"
    return client


def mails(web):
    return sorted(web.outbox.glob("*.eml")) if web.outbox.exists() else []


def last_code(web, to):
    for p in reversed(mails(web)):
        m = message_from_bytes(p.read_bytes())
        if m["To"] == to:
            found = re.search(r"\b(\d{6})\b", m["Subject"] or "")
            return found.group(1) if found else None
    return None


def register(web, email, name="Nina Lestari", pw=PW):
    c = web()
    assert c.post("/auth/register/start", json={"email": email}, headers=H).status_code == 202
    code = last_code(web, email.lower())
    r = c.post("/auth/register/complete", json={"email": email, "code": code, "displayName": name, "password": pw}, headers=H)
    return c, r


def actions(name):
    s = SessionLocal()
    try:
        return [(e.resource, e.detail) for e in s.scalars(select(AuditEvent).where(AuditEvent.action == name))]
    finally:
        s.close()


def test_config_lists_domains_and_policy(web):
    cfg = web().get("/auth/config").json()
    assert cfg["password"] is True and cfg["registration"] == "open" and cfg["domains"] == ["mindminutes.example"]


def test_register_new_person_then_session(web):
    c, r = register(web, "Nina@MindMinutes.Example")  # dinormalisasi ke huruf kecil
    assert r.status_code == 201 and r.json()["displayName"] == "Nina Lestari"
    me = c.get("/v1/review/me").json()
    assert me["email"] == "nina@mindminutes.example" and me["roles"] == []
    assert actions("auth.registered")[0][1] == {"binding": "new"}
    with session_scope() as s:
        h = s.scalars(select(PasswordCredential)).one().password_hash
        assert h.startswith("scrypt$12$8$1$") and PW not in h
    # daftar ulang: respons sama, tapi email berisi pemberitahuan tanpa kode (anti-enumerasi)
    before = len(mails(web))
    r = web().post("/auth/register/start", json={"email": "nina@mindminutes.example"}, headers=H)
    assert r.status_code == 202 and r.json()["status"] == "sent"
    assert len(mails(web)) == before + 1 and last_code(web, "nina@mindminutes.example") is None


def test_register_binds_existing_directory_person(web):
    c, r = register(web, "rina@mindminutes.example", name="Diabaikan")
    assert r.status_code == 201 and r.json()["personId"] == "u-rina" and r.json()["displayName"] == "Rina Wulandari"
    assert actions("auth.registered")[0][1] == {"binding": "directory"}


@pytest.mark.parametrize("email", ["a@evil.example", "a@mindminutes.example.evil.com", "a@sub.mindminutes.example", "a@mindminutes-example.com"])
def test_domain_must_match_exactly(web, email):
    r = web().post("/auth/register/start", json={"email": email}, headers=H)
    assert r.status_code == 422 and r.json()["reason"] == "domain_not_allowed" and mails(web) == []


@pytest.mark.parametrize("email", ["bukan-email", "a@b", "a b@mindminutes.example", "x" * 300 + "@mindminutes.example"])
def test_invalid_email_rejected(web, email):
    assert web().post("/auth/register/start", json={"email": email}, headers=H).json()["reason"] == "invalid_email"


def test_directory_and_closed_policies(web):
    assert cli(["set-registration", "directory"]) == 0
    c = web()
    assert c.post("/auth/register/start", json={"email": "orang.baru@mindminutes.example"}, headers=H).status_code == 202
    assert mails(web) == []  # bukan anggota direktori: respons sama, email tidak dikirim
    assert c.post("/auth/register/start", json={"email": "budi@mindminutes.example"}, headers=H).status_code == 202
    assert last_code(web, "budi@mindminutes.example")
    assert cli(["set-registration", "off"]) == 0
    r = c.post("/auth/register/start", json={"email": "budi@mindminutes.example"}, headers=H)
    assert r.status_code == 403 and r.json()["reason"] == "registration_closed"
    assert c.get("/auth/config").json()["registration"] == "off"


def test_code_attempts_expiry_and_rate_limit(web):
    c = web()
    email = "sari@mindminutes.example"
    c.post("/auth/register/start", json={"email": email}, headers=H)
    code = last_code(web, email)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        r = c.post("/auth/register/complete", json={"email": email, "code": wrong, "displayName": "Sari", "password": PW}, headers=H)
        assert r.json()["reason"] == "code_invalid"
    r = c.post("/auth/register/complete", json={"email": email, "code": code, "displayName": "Sari", "password": PW}, headers=H)
    assert r.json()["reason"] == "code_invalid"  # kode hangus setelah 5 percobaan (percobaan tercatat walau respons galat)
    c.post("/auth/register/start", json={"email": email}, headers=H)
    code2 = last_code(web, email)
    with session_scope() as s:
        rec = s.scalars(select(EmailCode).order_by(EmailCode.created_at.desc())).first()
        rec.expires_at = rec.created_at - timedelta(seconds=1)
    r = c.post("/auth/register/complete", json={"email": email, "code": code2, "displayName": "Sari", "password": PW}, headers=H)
    assert r.json()["reason"] == "code_invalid"
    n = len(mails(web))
    c.post("/auth/register/start", json={"email": email}, headers=H)  # kode ke-3 dalam 15 menit
    c.post("/auth/register/start", json={"email": email}, headers=H)  # ke-4: dibatasi (anti bom email), respons tetap 202
    assert len(mails(web)) == n + 1


@pytest.mark.parametrize("pw,reason", [("pendek", "password_too_short"), ("password123", "password_too_common"),
                                       ("andi-rahasia-kantor", "password_contains_email"), ("aaaaaaaaaaaa", "password_too_common")])
def test_weak_password_rejected_without_burning_code(web, pw, reason):
    c = web()
    email = "andi@mindminutes.example"
    c.post("/auth/register/start", json={"email": email}, headers=H)
    code = last_code(web, email)
    r = c.post("/auth/register/complete", json={"email": email, "code": code, "displayName": "Andi", "password": pw}, headers=H)
    assert r.status_code == 422 and r.json()["reason"] == reason
    r = c.post("/auth/register/complete", json={"email": email, "code": code, "displayName": "Andi", "password": PW}, headers=H)
    assert r.status_code == 201


def test_login_generic_errors_lockout_and_domain_removal(web, monkeypatch):
    register(web, "nina@mindminutes.example")
    c = web()
    ok = c.post("/auth/login", json={"email": "nina@mindminutes.example", "password": PW}, headers=H)
    assert ok.status_code == 200 and c.get("/v1/review/me").status_code == 200
    calls = []
    import mindminutes_engine.api.auth_email as ae
    monkeypatch.setattr(ae, "dummy_verify", lambda n: calls.append(n))
    wrong = web().post("/auth/login", json={"email": "nina@mindminutes.example", "password": "salah-salah-salah"}, headers=H)
    ghost = web().post("/auth/login", json={"email": "hantu@mindminutes.example", "password": "salah-salah-salah"}, headers=H)
    assert wrong.status_code == ghost.status_code == 401 and wrong.json() == ghost.json() == {"reason": "bad_credentials", "detail": "bad_credentials"}
    assert calls == [12]  # akun tak ada tetap menjalankan scrypt (waktu sama)
    for _ in range(4):
        web().post("/auth/login", json={"email": "nina@mindminutes.example", "password": "salah-salah-salah"}, headers=H)
    r = web().post("/auth/login", json={"email": "nina@mindminutes.example", "password": PW}, headers=H)
    assert r.status_code == 429 and r.json()["reason"] == "locked"
    assert len(actions("auth.locked")) == 1
    with session_scope() as s:
        s.scalars(select(PasswordCredential)).one().locked_until = None
    assert cli(["disallow-domain", "mindminutes.example"]) == 0
    assert web().post("/auth/login", json={"email": "nina@mindminutes.example", "password": "salah-salah-salah"}, headers=H).status_code == 401
    r = web().post("/auth/login", json={"email": "nina@mindminutes.example", "password": PW}, headers=H)
    assert r.status_code == 403 and r.json()["reason"] == "domain_not_allowed"


def test_inactive_account_only_revealed_after_correct_password(web):
    register(web, "nina@mindminutes.example")
    with session_scope() as s:
        s.scalars(select(Person).where(Person.email == "nina@mindminutes.example")).one().active = False
    assert web().post("/auth/login", json={"email": "nina@mindminutes.example", "password": "salah-salah-salah"}, headers=H).status_code == 401
    assert web().post("/auth/login", json={"email": "nina@mindminutes.example", "password": PW}, headers=H).json()["reason"] == "account_inactive"


def test_forgot_and_reset_revokes_sessions(web):
    old, _ = register(web, "nina@mindminutes.example")
    assert old.get("/v1/review/me").status_code == 200
    n = len(mails(web))
    assert web().post("/auth/password/forgot", json={"email": "hantu@mindminutes.example"}, headers=H).status_code == 202
    assert len(mails(web)) == n  # akun tidak ada: tidak ada email, respons sama
    c = web()
    assert c.post("/auth/password/forgot", json={"email": "nina@mindminutes.example"}, headers=H).status_code == 202
    code = last_code(web, "nina@mindminutes.example")
    assert c.post("/auth/password/reset", json={"email": "nina@mindminutes.example", "code": code, "password": "123"}, headers=H).json()["reason"] == "password_too_short"
    new = "teh-manis-hangat-sore"
    assert c.post("/auth/password/reset", json={"email": "nina@mindminutes.example", "code": code, "password": new}, headers=H).status_code == 204
    assert old.get("/v1/review/me").status_code == 401  # semua sesi lama dicabut
    assert web().post("/auth/login", json={"email": "nina@mindminutes.example", "password": PW}, headers=H).status_code == 401
    assert web().post("/auth/login", json={"email": "nina@mindminutes.example", "password": new}, headers=H).status_code == 200
    assert actions("auth.password_reset")[0][1] == {"sessions_revoked": 1}


def test_auth_posts_require_csrf_header_and_origin(web):
    c = web()
    for path, body in [("/auth/login", {"email": "a@mindminutes.example", "password": "x" * 10}), ("/auth/register/start", {"email": "a@mindminutes.example"}),
                       ("/auth/password/forgot", {"email": "a@mindminutes.example"})]:
        assert c.post(path, json=body).json()["reason"] == "csrf"
        assert c.post(path, json=body, headers={"X-Requested-With": "mindminutes", "Origin": "https://evil.example"}).status_code == 403


def test_roles_via_cli_show_in_me(web):
    c, _ = register(web, "rina@mindminutes.example")
    assert cli(["grant-role", "--person", "u-rina", "--role", "dpo"]) == 0
    assert cli(["grant-role", "--person", "u-rina", "--role", "admin"]) == 0
    assert c.get("/v1/review/me").json()["roles"] == ["admin", "dpo"]
    assert cli(["revoke-role", "--person", "u-rina", "--role", "admin"]) == 0
    assert c.get("/v1/review/me").json()["roles"] == ["dpo"]


def test_logout_password_session_has_no_idp_url(web):
    c, _ = register(web, "nina@mindminutes.example")
    r = c.post("/auth/logout", headers=H)
    assert r.json() == {"logoutUrl": None} and c.get("/v1/review/me").status_code == 401
