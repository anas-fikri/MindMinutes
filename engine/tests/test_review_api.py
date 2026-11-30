import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from mindminutes_engine.db import SessionLocal, session_scope
from mindminutes_engine.models import AuditEvent, Recording


@pytest.fixture()
def rv(env):
    """Klien review: Rina = notulis m-ops-kemarin; Budi = peserta; Dewi = bukan peserta."""
    from mindminutes_engine.api import create_app
    from mindminutes_engine.security import issue_user_token
    from mindminutes_engine.seed import seed_review_sample
    with session_scope() as s:
        seed_review_sample(s)
        tok = {p: issue_user_token(s, p)[1] for p in ("u-rina", "u-budi", "u-dewi")}
    app = create_app()

    def client(person):
        c = TestClient(app)
        c.headers["Authorization"] = f"Bearer {tok[person]}"
        return c
    return client


M = "/v1/review/meetings/m-ops-kemarin"


def test_acl_only_organizer_sees_draft(rv, env):
    assert rv("u-rina").get(M).status_code == 200
    assert rv("u-budi").get(M).status_code == 403          # peserta tidak lihat draf
    assert rv("u-budi").get(f"{M}/transcript").status_code == 403
    assert rv("u-dewi").get(f"{M}/minutes").status_code == 403
    c = TestClient(rv("u-rina").app)
    c.headers["Authorization"] = f"Bearer {env['token']}"   # token PERANGKAT tidak berlaku di API review
    assert c.get(M).status_code == 401
    lst = rv("u-rina").get("/v1/review/meetings").json()
    assert lst[0]["id"] == "m-ops-kemarin" and lst[0]["status"] == "ready_for_review" and lst[0]["pendingItems"] > 0


def test_publish_blocked_until_human_decides(rv):
    r = rv("u-rina")
    chk = r.get(f"{M}/publish-check").json()
    assert chk["ok"] is False
    assert {c["id"]: c["ok"] for c in chk["checks"]} == {"actions_owned": False, "decisions_decided": False, "no_unknown_source": True, "recipients": True}
    res = r.post(f"{M}/publish")
    assert res.status_code == 409 and res.json()["reason"] == "checks_failed"


def _cands(r):
    return r.get(f"{M}/candidates").json()


def test_full_review_then_publish(rv, env):
    r = rv("u-rina")
    parts = {p["displayName"]: p["id"] for p in r.get(M).json()["participants"]}
    cands = _cands(r)
    setuju = next(c for c in cands if c["quote"] == "Setuju.")
    # konfirmasi keputusan dari "Pembicara tidak dikenal" → cek no_unknown_source gagal
    r.patch(f"/v1/review/candidates/{setuju['id']}", json={"status": "confirmed"})
    assert {c["id"]: c["ok"] for c in r.get(f"{M}/publish-check").json()["checks"]}["no_unknown_source"] is False
    # beri nama cluster sekali → semua ucapannya berubah, sumber 'manual'
    segs = r.post(f"{M}/clusters/spk_3/identity", json={"participantId": parts["Sari Dewi"]}).json()
    assert {s["displayName"] for s in segs} == {"Sari Dewi"} and {s["identitySource"] for s in segs} == {"manual"}
    # tugas tanpa PIC tidak boleh dikonfirmasi
    for c in _cands(r):
        if c["kind"] == "action":
            assert r.patch(f"/v1/review/candidates/{c['id']}", json={"status": "confirmed"}).status_code == 200
    created = r.post(f"{M}/candidates", json={"kind": "action", "quote": "Kirim kontrak armada ke legal"}).json()
    assert r.patch(f"/v1/review/candidates/{created['id']}", json={"status": "confirmed"}).status_code == 422
    r.patch(f"/v1/review/candidates/{created['id']}", json={"ownerParticipantId": parts["Tamu 1 (vendor armada)"], "dueDate": "2026-12-11", "status": "confirmed"})
    assert r.patch(f"/v1/review/candidates/{created['id']}", json={"ownerParticipantId": "p-bukan-peserta"}).status_code == 422
    for c in _cands(r):
        if c["kind"] == "decision" and c["status"] == "suggested":
            r.patch(f"/v1/review/candidates/{c['id']}", json={"status": "confirmed" if "final" in c["quote"] or c["origin"] == "bookmark" else "dismissed"})
    seg_id = r.get(f"{M}/transcript").json()[0]["id"]
    assert r.patch(f"/v1/review/segments/{seg_id}", json={"text": "Minggu ini volume linehaul Surabaya naik 12%."}).json()["corrections"][-1]["rule"] == "manual"
    r.put(f"{M}/notes", json={"notes": "Evaluasi armada minggu depan."})
    assert r.get(f"{M}/publish-check").json()["ok"] is True

    mom = r.post(f"{M}/publish").json()
    snap = mom["snapshot"]
    assert mom["version"] == 1 and snap["publishedBy"] == "Rina Wulandari"
    assert {a["owner"] for a in snap["actions"]} == {"Andi Pratama", "Budi Santoso", "Tamu 1 (vendor armada)"}
    assert any("final" in d["text"] for d in snap["decisions"]) and snap["notes"] == "Evaluasi armada minggu depan."
    # setelah terbit: draf terkunci, peserta bisa baca MoM, non-peserta tidak
    assert r.patch(f"/v1/review/candidates/{created['id']}", json={"status": "dismissed"}).status_code == 409
    assert rv("u-budi").get(f"{M}/minutes").json()["snapshot"]["title"].startswith("Rapat Operasional")
    assert rv("u-dewi").get(f"{M}/minutes").status_code == 403
    s = SessionLocal()
    actions = [e.action for e in s.scalars(select(AuditEvent).order_by(AuditEvent.id))]
    assert "minutes.published" in actions and "speaker.renamed" in actions
    s.close()


def test_audio_slice_and_purge(rv, env):
    r = rv("u-rina")
    wav = r.get(f"{M}/audio", params={"start": 0.5, "end": 6.5})
    assert wav.status_code == 200 and wav.headers["content-type"] == "audio/wav" and wav.content[:4] == b"RIFF"
    assert len(wav.content) == 44 + int(6.0 * 16000) * 2
    assert r.get(f"{M}/audio", params={"start": 0, "end": 90}).status_code == 422
    assert rv("u-budi").get(f"{M}/audio", params={"start": 0, "end": 5}).status_code == 403
    s = SessionLocal()
    played = [e for e in s.scalars(select(AuditEvent).where(AuditEvent.action == "audio.played"))]
    assert len(played) == 1 and played[0].actor == "person:u-rina" and played[0].detail["start"] == 0.5 and played[0].detail["end"] == 6.5
    rec = s.scalars(select(Recording).where(Recording.meeting_id == "m-ops-kemarin")).first()
    from mindminutes_engine.models import utcnow
    rec.audio_purged_at = utcnow(); s.commit(); s.close()
    assert r.get(f"{M}/audio", params={"start": 0, "end": 5}).status_code == 410
    assert r.get(M).json()["audioAvailable"] is False


def test_not_me_by_attributed_person(rv):
    r = rv("u-rina")
    budi_seg = next(s for s in r.get(f"{M}/transcript").json() if s["displayName"] == "Budi Santoso")
    assert rv("u-dewi").post(f"/v1/review/segments/{budi_seg['id']}/not-me").status_code == 403
    assert rv("u-budi").post(f"/v1/review/segments/{budi_seg['id']}/not-me").status_code == 204
    seg = next(s for s in r.get(f"{M}/transcript").json() if s["id"] == budi_seg["id"])
    assert seg["identitySource"] == "unknown" and seg["needsReview"] and "not_me_reported" in seg["flags"]
