import json
import uuid

from sqlalchemy import select

from mindminutes_engine import audit
from mindminutes_engine.db import SessionLocal
from mindminutes_engine.models import AuditEvent, Chunk, Job
from mindminutes_engine.pipeline.providers import FakeASR
from mindminutes_engine.pipeline.run import Providers
from mindminutes_engine.worker import run_one

from .conftest import tone_wav


def _parts(client, mid):
    return {p["id"]: p for p in client.get(f"/v1/meetings/{mid}/participants").json()}


def test_auth_and_room_scope(client, env):
    assert client.get("/v1/rooms/room-merapi-3/meetings", headers={"Authorization": ""}).status_code == 401
    assert client.get("/v1/rooms/room-merapi-3/meetings", headers={"Authorization": "Bearer salah"}).status_code == 401
    other = {"Authorization": f"Bearer {env['other']}"}
    assert client.get("/v1/rooms/room-merapi-3/meetings", headers=other).status_code == 403
    assert client.get("/v1/meetings/m-ops", headers=other).status_code == 403
    r = client.get("/v1/rooms/room-merapi-3/meetings")
    assert r.status_code == 200 and [m["id"] for m in r.json()] == ["m-ops", "m-sla"]


def test_contract_shape_matches_recorder_types(client):
    m = client.get("/v1/meetings/m-ops").json()
    assert set(m) == {"id", "title", "roomName", "startsAt", "sensitivity", "retentionDaysAudio", "aiUsage", "noticeVersion", "participants"}
    p = m["participants"][0]
    assert set(p) == {"id", "displayName", "kind", "present", "recordingConsent", "voiceprintActive"}
    states = {x["displayName"]: x["recordingConsent"] for x in m["participants"]}
    assert states["Rina Wulandari"] == "granted" and states["Tamu 1 (vendor armada)"] == "pending"
    sla = {x["displayName"]: x["recordingConsent"] for x in client.get("/v1/meetings/m-sla").json()["participants"]}
    assert sla["Dewi Lestari"] == "declined"


def test_consent_gate_then_guest_qr_flow(client):
    r = client.post("/v1/meetings/m-ops/recordings")
    assert r.status_code == 409 and r.json() == {"reason": "consent_missing", "participantIds": ["g-1"]}

    link = client.post("/v1/meetings/m-ops/participants/g-1/consent-link").json()
    assert link["url"].startswith("http://testserver/s/") and len(link["shortCode"]) == 6
    page = client.get(f"/s/{link['shortCode']}", headers={"Authorization": ""})
    assert page.status_code == 200 and "Rapat Operasional Hub Surabaya" in page.text
    assert 'value="granted"' in page.text and 'value="declined"' in page.text  # dua pilihan setara
    assert "Tidak</b> dipakai untuk mengenali" in page.text  # tamu tanpa voiceprint
    done = client.post(f"/s/{link['shortCode']}", data={"decision": "granted"}, headers={"Authorization": ""})
    assert done.status_code == 200 and "tercatat" in done.text
    assert _parts(client, "m-ops")["g-1"]["recordingConsent"] == "granted"

    r1 = client.post("/v1/meetings/m-ops/recordings")
    r2 = client.post("/v1/meetings/m-ops/recordings")
    assert r1.status_code == 201 and r1.json()["recordingId"] == r2.json()["recordingId"]  # idempoten


def test_guest_link_invalid_and_html_escaped(client):
    assert client.get("/s/ZZZZZZ").status_code == 410
    client.post("/v1/meetings/m-ops/guests", json={"displayName": "<script>alert(1)</script>"})
    gid = [p for p in _parts(client, "m-ops").values() if p["displayName"].startswith("<script")][0]["id"]
    code = client.post(f"/v1/meetings/m-ops/participants/{gid}/consent-link").json()["shortCode"]
    html = client.get(f"/s/{code}").text
    assert "<script>alert" not in html and "&lt;script&gt;" in html


def test_declined_meeting_cannot_record_but_absent_does_not_block(client):
    assert client.post("/v1/meetings/m-sla/recordings").status_code == 409
    sla = client.get("/v1/meetings/m-sla").json()["participants"]
    dewi = next(p for p in sla if p["displayName"] == "Dewi Lestari")
    client.put(f"/v1/meetings/m-sla/participants/{dewi['id']}/attendance", json={"present": False})
    assert client.post("/v1/meetings/m-sla/recordings").status_code == 201


def test_verbal_consent_evidence_is_encrypted(client, env):
    r = client.post("/v1/meetings/m-ops/consents/verbal", files={"clip": ("c.webm", b"KLIP-PERSETUJUAN-LISAN" * 10, "audio/webm")},
                    data={"participantIds": json.dumps(["g-1"]), "noticeVersion": "v1.2"})
    assert r.status_code == 200
    assert {p["id"]: p for p in r.json()}["g-1"]["recordingConsent"] == "granted"
    files = list((env["data"] / "consent-evidence").rglob("*.bin"))
    assert files and b"KLIP-PERSETUJUAN" not in files[0].read_bytes()
    bad = client.post("/v1/meetings/m-ops/consents/verbal", files={"clip": ("c.webm", b"x", "audio/webm")},
                      data={"participantIds": json.dumps(["g-1"]), "noticeVersion": "v0"})
    assert bad.status_code == 409


def _start(client):
    client.post("/v1/meetings/m-ops/consents/verbal", files={"clip": ("c.webm", b"klip", "audio/webm")},
                data={"participantIds": json.dumps(["g-1"]), "noticeVersion": "v1.2"})
    return client.post("/v1/meetings/m-ops/recordings").json()["recordingId"]


def test_chunk_upload_validation_and_encryption(client, env):
    rid = _start(client)
    assert client.put(f"/v1/recordings/{rid}/chunks/0", content=b"x", headers={"Content-Type": "text/plain"}).status_code == 415
    big = b"0" * (5 * 1024 * 1024 + 1)
    assert client.put(f"/v1/recordings/{rid}/chunks/0", content=big, headers={"Content-Type": "audio/webm"}).status_code == 413
    wav = tone_wav([(1.0, 440)])
    assert client.put(f"/v1/recordings/{rid}/chunks/0", content=wav, headers={"Content-Type": "audio/wav"}).status_code == 204
    assert client.put(f"/v1/recordings/{rid}/chunks/0", content=wav, headers={"Content-Type": "audio/wav"}).status_code == 204
    s = SessionLocal()
    assert s.scalar(select(Chunk).where(Chunk.recording_id == rid)).size == len(wav)
    s.close()
    stored = next((env["data"] / "audio" / rid).glob("*.bin")).read_bytes()
    assert b"RIFF" not in stored and b"WAVE" not in stored


def test_end_to_end_pipeline_with_fake_asr(client):
    rid = _start(client)
    # 3 giliran ucapan dipisah hening 2 dtk, dikirim dalam 2 potongan
    c0 = tone_wav([(2.0, 300), (2.0, 0), (2.0, 300)])
    c1 = tone_wav([(2.0, 0), (2.5, 300), (1.0, 0)])
    for i, c in enumerate([c0, c1]):
        client.put(f"/v1/recordings/{rid}/chunks/{i}", content=c, headers={"Content-Type": "audio/wav"})
    bid = str(uuid.uuid4())
    client.post("/v1/meetings/m-ops/bookmarks", json={"id": bid, "kind": "decision", "at": 4.5})
    client.post("/v1/meetings/m-ops/bookmarks", json={"id": bid, "kind": "decision", "at": 4.5})  # idempoten
    assert client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 2}).status_code == 202

    script = ["Volume lain hol Surabaya naik dua belas persen.",
              "Oke kita sepakat tambah dua truk mulai Senin.",
              "Pak Budi, tolong cek POD pending di Rungkut besok ya."]
    assert run_one(Providers(FakeASR(script), None))
    st = client.get("/v1/meetings/m-ops/status").json()
    assert st["status"] == "ready_for_review" and st["recordingStatus"] == "processed"

    seg = client.get("/v1/meetings/m-ops/transcript").json()
    assert [s["text"] for s in seg][0] == "Volume linehaul Surabaya naik dua belas persen."  # koreksi glosarium
    assert seg[0]["corrections"][0] == {"from": "lain hol", "to": "linehaul", "rule": "variant"}
    assert all(s["identitySource"] == "unknown" for s in seg)  # tanpa embedder → tidak ada nama tebakan

    cands = client.get("/v1/meetings/m-ops/candidates").json()
    dec = [c for c in cands if c["kind"] == "decision"]
    act = [c for c in cands if c["kind"] == "action"]
    assert dec and dec[0]["origin"] == "bookmark"
    assert act and act[0]["ownerName"] == "Budi Santoso" and act[0]["ownerSource"] == "mentioned"
    assert act[0]["status"] == "suggested"  # tidak pernah terbit tanpa manusia


def test_job_waits_for_missing_chunks(client):
    rid = _start(client)
    client.put(f"/v1/recordings/{rid}/chunks/0", content=tone_wav([(1.0, 300)]), headers={"Content-Type": "audio/wav"})
    client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 2})
    assert run_one(Providers(FakeASR(), None))
    s = SessionLocal()
    job = s.scalars(select(Job)).first()
    assert job.status == "queued" and "menunggu potongan" in job.last_error
    s.close()
    assert client.get("/v1/meetings/m-ops/status").json()["status"] == "processing"


def test_manual_notes_flow(client):
    r = client.put("/v1/meetings/m-sla/manual-notes", json={
        "notes": "On-time Jabodetabek 95,2%.\n- Pak Yudi, tolong kirim laporan SLA paling lambat Jumat.",
        "bookmarks": [{"id": str(uuid.uuid4()), "kind": "decision", "at": 30, "note": "Target SLA naik ke 97%"}]})
    assert r.status_code == 202
    assert run_one(Providers(FakeASR(), None))
    cands = client.get("/v1/meetings/m-sla/candidates").json()
    assert any(c["kind"] == "decision" and c["quote"] == "Target SLA naik ke 97%" for c in cands)
    act = [c for c in cands if c["kind"] == "action"][0]
    assert act["ownerName"] == "Yudi Hartono" and act["dueDate"]


def test_audit_chain_detects_tampering(client):
    client.post("/v1/meetings/m-ops/recordings")  # 409 → tercatat
    s = SessionLocal()
    assert audit.verify_chain(s) == (True, None)
    ev = s.scalars(select(AuditEvent).where(AuditEvent.action == "recording.rejected")).first()
    assert ev.detail["missing"] == ["g-1"]
    ev.detail = {"missing": []}  # coba hapus jejak
    s.commit()
    ok, bad = audit.verify_chain(s)
    assert not ok and bad == ev.id
    s.close()


def test_revoked_device(client):
    from mindminutes_engine.cli import main
    s = SessionLocal()
    from mindminutes_engine.models import Device
    dev = s.scalars(select(Device).where(Device.room_id == "room-merapi-3")).first()
    s.close()
    assert main(["revoke-device", dev.id]) == 0
    assert client.get("/v1/meetings/m-ops").status_code == 401


def test_glossary_not_injected_into_asr_by_default(client):
    """Uji 30 Nov 2026: hotwords glosarium membuat Whisper berhalusinasi 'POD Rungkut Surabaya'. Default: mati."""
    class SpyASR(FakeASR):
        contexts: list[str] = []
        def transcribe(self, audio, context):
            self.contexts.append(context)
            return super().transcribe(audio, context)
    rid = _start(client)
    client.put(f"/v1/recordings/{rid}/chunks/0", content=tone_wav([(1.0, 0), (2.0, 300), (1.0, 0)]), headers={"Content-Type": "audio/wav"})
    client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 1})
    spy = SpyASR(["Volume lain hol naik."])
    assert run_one(Providers(spy, None))
    assert spy.contexts == [""]
    assert client.get("/v1/meetings/m-ops/transcript").json()[0]["text"] == "Volume linehaul naik."  # koreksi pasca-ASR tetap jalan
