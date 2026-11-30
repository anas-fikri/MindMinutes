"""Konsol Admin & DPO (D-010): RBAC, pemisahan tugas, perangkat, domain, DSR + SLA, audit."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from mindminutes_engine.cli import main as cli
from mindminutes_engine.db import SessionLocal, session_scope
from mindminutes_engine.models import AuditEvent, DataRequest, utcnow

ORIGIN = "http://localhost:5174"
H = {"X-Requested-With": "mindminutes", "Origin": ORIGIN}


@pytest.fixture()
def who(env):
    """Rina = admin, Sari = dpo, Budi = karyawan biasa (token PoC; mode cookie diuji di tes auth)."""
    from mindminutes_engine.api import create_app
    from mindminutes_engine.security import issue_user_token
    from mindminutes_engine.seed import seed_review_sample
    with session_scope() as s:
        seed_review_sample(s)
        tok = {p: issue_user_token(s, p)[1] for p in ("u-rina", "u-sari", "u-budi")}
    cli(["grant-role", "--person", "u-rina", "--role", "admin"])
    cli(["grant-role", "--person", "u-sari", "--role", "dpo"])
    app = create_app()

    def client(p):
        return TestClient(app, headers={"Authorization": f"Bearer {tok[p]}"})
    return client


def test_rbac_and_separation_of_duties(who):
    assert who("u-budi").get("/v1/admin/users").status_code == 403
    assert who("u-budi").get("/v1/dpo/requests").status_code == 403
    assert who("u-rina").get("/v1/admin/users").status_code == 200
    assert who("u-rina").get("/v1/dpo/audit").status_code == 403      # admin tidak membaca audit
    assert who("u-rina").get("/v1/dpo/requests").status_code == 403   # admin tidak membaca isi DSR
    assert who("u-sari").get("/v1/dpo/audit").status_code == 200
    assert who("u-sari").get("/v1/admin/devices").status_code == 403  # DPO tidak mengubah sistem


def test_users_roles_last_admin_guard_and_deactivation(who):
    rina = who("u-rina")
    users = {u["id"]: u for u in rina.get("/v1/admin/users").json()}
    assert users["u-rina"]["roles"] == ["admin"] and users["u-sari"]["roles"] == ["dpo"]
    assert rina.put("/v1/admin/users/u-rina/roles", json={"roles": []}).json()["detail"] == "last_admin"
    assert rina.put("/v1/admin/users/u-budi/roles", json={"roles": ["admin", "root"]}).status_code == 422
    assert rina.put("/v1/admin/users/u-budi/roles", json={"roles": ["admin"]}).json()["roles"] == ["admin"]
    assert rina.put("/v1/admin/users/u-rina/roles", json={"roles": []}).status_code == 200  # ada admin lain → boleh
    budi = who("u-budi")
    assert budi.patch("/v1/admin/users/u-budi", json={"active": False}).json()["detail"] == "self"
    assert budi.patch("/v1/admin/users/u-andi", json={"active": False}).json()["active"] is False
    assert [u for u in budi.get("/v1/admin/users", params={"q": "andi"}).json()][0]["active"] is False


def test_create_directory_user_requires_allowed_domain(who):
    rina = who("u-rina")
    assert rina.post("/v1/admin/users", json={"displayName": "Tamu", "email": "x@luar.example"}).json()["detail"] == "domain_not_allowed"
    r = rina.post("/v1/admin/users", json={"displayName": "Dina Kurnia", "email": "Dina@MindMinutes.Example"})
    assert r.status_code == 201 and r.json()["email"] == "dina@mindminutes.example" and r.json()["hasPassword"] is False
    assert rina.post("/v1/admin/users", json={"displayName": "Dina 2", "email": "dina@mindminutes.example"}).status_code == 409


def test_domains_and_registration_policy(who):
    rina = who("u-rina")
    assert rina.post("/v1/admin/domains", json={"domain": "*.evil.example"}).json()["detail"] == "invalid_domain"
    assert rina.post("/v1/admin/domains", json={"domain": "@Cabang.MindMinutes.Example"}).json()["domains"] == ["cabang.mindminutes.example", "mindminutes.example"]
    assert rina.delete("/v1/admin/domains/cabang.mindminutes.example").json()["domains"] == ["mindminutes.example"]
    assert rina.put("/v1/admin/settings/registration", json={"policy": "directory"}).json() == {"registration": "directory"}
    assert TestClient(rina.app).get("/auth/config").json()["registration"] == "directory"
    assert rina.put("/v1/admin/settings/registration", json={"policy": "semua"}).status_code == 422


def test_device_token_shown_once_and_revocation_works(who):
    rina = who("u-rina")
    r = rina.post("/v1/admin/devices", json={"roomId": "room-merapi-3", "label": "Tablet cadangan"})
    assert r.status_code == 201
    token, dev = r.json()["token"], r.json()["device"]
    assert token.startswith("mmd_") and "token" not in dev
    assert all("token" not in d for d in rina.get("/v1/admin/devices").json())  # tidak pernah tampil lagi
    tablet = TestClient(rina.app, headers={"Authorization": f"Bearer {token}"})
    assert tablet.get("/v1/rooms/room-merapi-3/meetings").status_code == 200
    assert rina.post(f"/v1/admin/devices/{dev['id']}/revoke").json()["revokedAt"]
    assert tablet.get("/v1/rooms/room-merapi-3/meetings").status_code == 401
    assert rina.post("/v1/admin/devices", json={"roomId": "tidak-ada", "label": "Tablet X"}).status_code == 404


def test_glossary_crud(who):
    rina = who("u-rina")
    n = len(rina.get("/v1/admin/glossary").json())
    g = rina.post("/v1/admin/glossary", json={"canonical": "cross-dock", "variants": ["Kros Dok", "cross-dock", "krosdok"], "lang": "en"}).json()
    assert g["variants"] == ["kros dok", "krosdok"]
    assert rina.post("/v1/admin/glossary", json={"canonical": "Cross-Dock"}).status_code == 409
    assert rina.delete(f"/v1/admin/glossary/{g['id']}").status_code == 204
    assert len(rina.get("/v1/admin/glossary").json()) == n


def test_retention_is_read_only_view(who):
    r = who("u-rina").get("/v1/admin/retention").json()
    assert r["audioDaysDefault"] == 30 and r["voiceprintIdleDays"] == 365 and r["dsrSlaHours"] == 72 and r["recordingsWithAudio"] >= 1


def _dsr(person="u-budi", hours_left=72.0):
    with session_scope() as s:
        now = utcnow()
        r = DataRequest(person_id=person, kind="erasure", meeting_id="m-ops-kemarin", details="Mohon hapus ucapan saya.", created_at=now,
                        due_at=now + timedelta(hours=hours_left))
        s.add(r); s.flush()
        return r.id


def test_dsr_queue_sla_and_transitions(who):
    late, soon, ok = _dsr(hours_left=-5), _dsr(hours_left=10), _dsr(hours_left=60)
    sari = who("u-sari")
    q = sari.get("/v1/dpo/requests").json()
    assert [x["id"] for x in q] == [late, soon, ok] and [x["sla"] for x in q] == ["overdue", "soon", "ok"]
    assert q[0]["personName"] == "Budi Santoso" and q[0]["personEmail"] == "budi@mindminutes.example"
    s = sari.get("/v1/dpo/summary").json()
    assert (s["overdue"], s["dueSoon"], s["open"], s["inProgress"]) == (1, 1, 3, 0)
    assert sari.patch(f"/v1/dpo/requests/{late}", json={"status": "in_progress"}).json()["status"] == "in_progress"
    assert sari.patch(f"/v1/dpo/requests/{late}", json={"status": "done", "resolution": "ok"}).json()["detail"] == "resolution_required"
    done = sari.patch(f"/v1/dpo/requests/{late}", json={"status": "done", "resolution": "Ucapan menit 13 sudah dihapus dari transkrip."}).json()
    assert done["sla"] == "done" and done["resolvedAt"]
    assert sari.patch(f"/v1/dpo/requests/{late}", json={"status": "rejected", "resolution": "x" * 20}).status_code == 409
    # pemohon melihat jawaban di Privasi Saya
    req = next(r for r in who("u-budi").get("/v1/privacy").json()["requests"] if r["id"] == late)
    assert req["status"] == "done" and req["resolution"].startswith("Ucapan menit 13")
    assert [x["id"] for x in sari.get("/v1/dpo/requests", params={"status": "closed"}).json()] == [late]


def test_audit_log_pagination_filter_and_verify(who):
    sari = who("u-sari")
    for i in range(7):
        who("u-rina").post("/v1/admin/domains", json={"domain": f"d{i}.mindminutes.example"})
    page = sari.get("/v1/dpo/audit", params={"limit": 5}).json()
    assert len(page["items"]) == 5 and page["nextBefore"]
    ids = [x["id"] for x in page["items"]]
    assert ids == sorted(ids, reverse=True)
    nxt = sari.get("/v1/dpo/audit", params={"limit": 5, "before": page["nextBefore"]}).json()
    assert max(x["id"] for x in nxt["items"]) < min(ids)
    dom = sari.get("/v1/dpo/audit", params={"action": "domain.allowed"}).json()["items"]
    assert len(dom) == 7 and all(x["actorLabel"] == "Rina Wulandari" for x in dom)
    assert {x["action"] for x in sari.get("/v1/dpo/audit", params={"action": "role."}).json()["items"]} == {"role.changed"}
    assert "domain.allowed" in sari.get("/v1/dpo/audit/actions").json()
    v = sari.get("/v1/dpo/audit/verify").json()
    assert v["ok"] is True and v["brokenAt"] is None and v["count"] > 7
    with session_scope() as s:  # manipulasi diam-diam → terdeteksi
        ev = s.scalars(select(AuditEvent).where(AuditEvent.action == "domain.allowed")).first()
        ev.detail = {"diubah": True}
    v = sari.get("/v1/dpo/audit/verify").json()
    assert v["ok"] is False and v["brokenAt"] == ev.id
