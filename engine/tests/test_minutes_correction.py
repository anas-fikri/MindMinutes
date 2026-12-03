"""Koreksi notulen setelah terbit: versi baru, versi lama tetap terlihat sampai versi koreksi terbit."""
from sqlalchemy import select

from mindminutes_engine.db import SessionLocal
from mindminutes_engine.models import AuditEvent

from .test_review_api import M, rv  # noqa: F401  (fixture rv dipakai lewat nama)


def _publish_v1(r):
    parts = {p["displayName"]: p["id"] for p in r.get(M).json()["participants"]}
    r.post(f"{M}/clusters/spk_3/identity", json={"participantId": parts["Sari Dewi"]})
    for c in r.get(f"{M}/candidates").json():
        if c["kind"] == "action":
            body = {"status": "confirmed"} if c["ownerParticipantId"] else {"ownerParticipantId": parts["Andi Pratama"], "status": "confirmed"}
            assert r.patch(f"/v1/review/candidates/{c['id']}", json=body).status_code == 200
        elif c["status"] == "suggested":
            r.patch(f"/v1/review/candidates/{c['id']}", json={"status": "dismissed" if c["quote"] == "Setuju." else "confirmed"})
    mom = r.post(f"{M}/publish")
    assert mom.status_code == 200, mom.text
    return mom.json()


def _audit(action):
    s = SessionLocal()
    try:
        return [e.detail for e in s.scalars(select(AuditEvent).where(AuditEvent.action == action))]
    finally:
        s.close()


def test_reopen_correct_republish(rv):
    r = rv("u-rina")
    assert r.post(f"{M}/reopen").status_code == 409  # belum terbit
    v1 = _publish_v1(r)
    assert rv("u-budi").post(f"{M}/reopen").status_code == 403  # peserta bukan organizer

    assert r.post(f"{M}/reopen").status_code == 200
    assert r.get(M).json()["status"] == "ready_for_review"
    assert r.get(M).json()["publishedVersion"] == 1
    assert _audit("minutes.reopened") == [{"version": 1}]
    # selama dikoreksi peserta tetap melihat versi 1
    assert rv("u-budi").get(f"{M}/minutes").json()["version"] == 1

    r.put(f"{M}/notes", json={"notes": "Evaluasi armada dimajukan ke Kamis."})
    res = r.post(f"{M}/publish")
    assert res.status_code == 422 and res.json()["reason"] == "correction_note_required"
    res = r.post(f"{M}/publish", json={"correctionNote": "pendek"})
    assert res.status_code == 422
    v2 = r.post(f"{M}/publish", json={"correctionNote": "Tanggal evaluasi armada salah tulis."}).json()
    assert v2["version"] == 2 and v2["snapshot"]["correctionNote"] == "Tanggal evaluasi armada salah tulis."
    assert v2["snapshot"]["notes"] == "Evaluasi armada dimajukan ke Kamis."
    assert _audit("minutes.published")[-1]["correction_note"] == "Tanggal evaluasi armada salah tulis."
    assert "correctionNote" not in v1["snapshot"]

    budi = rv("u-budi")
    assert budi.get(f"{M}/minutes").json()["version"] == 2
    versions = budi.get(f"{M}/minutes/versions").json()
    assert [(v["version"], v["correctionNote"]) for v in versions] == [(2, "Tanggal evaluasi armada salah tulis."), (1, None)]
    assert budi.get(f"{M}/minutes", params={"version": 1}).json()["snapshot"]["notes"] == ""
    assert budi.get(f"{M}/minutes", params={"version": 9}).status_code == 404
    assert rv("u-dewi").get(f"{M}/minutes/versions").status_code == 403


def test_minutes_can_reopen_flag(rv):
    r = rv("u-rina")
    _publish_v1(r)
    assert r.get(f"{M}/minutes").json()["canReopen"] is True
    assert rv("u-budi").get(f"{M}/minutes").json()["canReopen"] is False
    r.post(f"{M}/reopen")
    assert r.get(f"{M}/minutes").json()["canReopen"] is False  # sudah dibuka untuk koreksi
