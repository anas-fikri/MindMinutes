"""Status & perpanjangan sesi web (peringatan sesi akan habis di UI)."""
from datetime import datetime, timedelta

from mindminutes_engine.db import session_scope
from mindminutes_engine.models import WebSession

from .test_auth_email import H, register, web  # noqa: F401  (fixture web dipakai lewat nama)


def _ws():
    with session_scope() as s:
        ws = s.query(WebSession).one()
        return ws.last_seen_at, ws.expires_at


def _age(minutes: int):
    with session_scope() as s:
        ws = s.query(WebSession).one()
        ws.last_seen_at = ws.last_seen_at - timedelta(minutes=minutes)


def test_status_reports_deadlines_without_extending(web):
    c, r = register(web, "nina@mindminutes.example")
    assert r.status_code == 201
    _age(30)
    before, absolute = _ws()
    st = c.get("/auth/session")
    assert st.status_code == 200
    body = st.json()
    idle = datetime.fromisoformat(body["idleExpiresAt"])
    assert abs((idle.replace(tzinfo=None) - (before.replace(tzinfo=None) + timedelta(minutes=60))).total_seconds()) < 2
    assert datetime.fromisoformat(body["absoluteExpiresAt"]).replace(tzinfo=None) == absolute.replace(tzinfo=None)
    assert body["idleMinutes"] == 60
    assert _ws()[0] == before  # status TIDAK memperpanjang sesi (polling tidak boleh menahan sesi tetap hidup)


def test_extend_requires_csrf_and_resets_idle(web):
    c, _ = register(web, "nina@mindminutes.example")
    _age(50)
    assert c.post("/auth/session/extend").status_code == 403  # tanpa header CSRF/Origin
    r = c.post("/auth/session/extend", headers=H)
    assert r.status_code == 200
    idle = datetime.fromisoformat(r.json()["idleExpiresAt"]).replace(tzinfo=None)
    assert idle > datetime.utcnow() + timedelta(minutes=59)


def test_extend_cannot_pass_absolute_limit(web):
    c, _ = register(web, "nina@mindminutes.example")
    with session_scope() as s:
        ws = s.query(WebSession).one()
        ws.expires_at = datetime.utcnow() + timedelta(minutes=2)
        absolute = ws.expires_at
    body = c.post("/auth/session/extend", headers=H).json()
    assert datetime.fromisoformat(body["absoluteExpiresAt"]).replace(tzinfo=None) == absolute
    assert 0 < body["absoluteRemainingS"] <= 120 and body["idleRemainingS"] > 3500
    with session_scope() as s:
        s.query(WebSession).one().expires_at = datetime.utcnow() - timedelta(seconds=1)
    assert c.post("/auth/session/extend", headers=H).status_code == 401


def test_expired_session_reports_reason(web):
    c, _ = register(web, "nina@mindminutes.example")
    _age(61)
    r = c.get("/auth/session")
    assert r.status_code == 401 and r.json()["reason"] == "session_expired"
    assert "set-cookie" not in r.headers  # tidak menghapus cookie: bisa milik login baru di tab lain
    assert c.post("/auth/session/extend", headers=H).status_code == 401


def test_no_cookie_is_401(web):
    r = web().get("/auth/session")
    assert r.status_code == 401 and r.json()["reason"] == "no_session"
