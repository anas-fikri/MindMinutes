"""Privasi Saya: hak subjek data swalayan (UU PDP) — akses, salinan, tarik persetujuan, jeda, hapus, DSR, riwayat akses."""
import json
from datetime import datetime

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from mindminutes_engine.consent import RECORDING, state_of
from mindminutes_engine.db import SessionLocal, VaultSession, session_scope
from mindminutes_engine.models import AuditEvent, ConsentRecord, Meeting
from mindminutes_engine.pipeline.providers import FakeASR
from mindminutes_engine.pipeline.run import Providers
from mindminutes_engine.vault import Vault
from mindminutes_engine.worker import run_one

from .conftest import ToneEmbedder, tone_wav
from .test_identity_retention import _enroll

P = "/v1/privacy"


@pytest.fixture()
def me(env):
    """Klien per orang (token PoC; mode SSO diuji di test_auth_oidc). Budi punya voiceprint & 2 ucapan di m-ops-kemarin."""
    from mindminutes_engine.api import create_app
    from mindminutes_engine.security import issue_user_token
    from mindminutes_engine.seed import seed_review_sample
    with session_scope() as s:
        seed_review_sample(s)
        tok = {p: issue_user_token(s, p)[1] for p in ("u-rina", "u-budi", "u-dewi")}
    vs = VaultSession()
    Vault(vs).enroll("u-budi", np.ones(8, np.float32), "t"); vs.commit(); vs.close()
    app = create_app()

    def client(person):
        c = TestClient(app)
        c.headers["Authorization"] = f"Bearer {tok[person]}"
        return c
    return client


def audit_actions():
    s = SessionLocal()
    try:
        return [(e.action, e.actor) for e in s.scalars(select(AuditEvent).order_by(AuditEvent.id))]
    finally:
        s.close()


def test_overview_shows_only_my_data(me):
    o = me("u-budi").get(P).json()
    assert o["displayName"] == "Budi Santoso" and o["email"] == "budi@mindminutes.example"
    assert o["standing"] == {"recording": "granted", "voiceprint": "granted", "local_ai_summary": "none"}
    assert o["voiceprint"]["enrolled"] is True and o["voiceprint"]["paused"] is False and o["voiceprint"]["autoDeleteAt"]
    mk = next(m for m in o["meetings"] if m["meetingId"] == "m-ops-kemarin")
    assert mk["role"] == "participant" and mk["mySegments"] == 2 and mk["bySource"] == {"voiceprint": 2}
    assert all(c["purpose"] in ("recording", "voiceprint") for c in o["consents"]) and o["dsrSlaHours"] == 72
    segs = me("u-budi").get(f"{P}/meetings/m-ops-kemarin/segments").json()
    assert len(segs) == 2 and all("Rungkut" in s["text"] or "laporannya" in s["text"] for s in segs)
    assert me("u-dewi").get(f"{P}/meetings/m-ops-kemarin/segments").json() == []  # bukan ucapannya


def test_withdraw_recording_is_prospective_and_regrant(me):
    c = me("u-budi")
    assert c.post(f"{P}/consents/recording/withdraw").json()["standing"]["recording"] == "not_granted"
    s = SessionLocal()
    m = s.get(Meeting, "m-ops")
    budi = next(p for p in m.participants if p.person_id == "u-budi")
    assert state_of(s, budi, RECORDING, "m-ops") == "pending"  # ditanya ulang per rapat, bukan ditolak
    old = s.scalars(select(ConsentRecord).where(ConsentRecord.subject_key == "person:u-budi", ConsentRecord.purpose == "recording")).one()
    assert old.withdrawn_at is not None  # append-only: bukti lama tetap ada
    s.close()
    assert c.post(f"{P}/consents/recording/grant").json()["standing"]["recording"] == "granted"
    assert ("consent.withdrawn", "person:u-budi") in audit_actions() and ("consent.granted", "person:u-budi") in audit_actions()


def test_voiceprint_withdraw_deletes_vector_and_cannot_be_regranted_by_toggle(me):
    c = me("u-budi")
    o = c.post(f"{P}/consents/voiceprint/withdraw").json()
    assert o["voiceprint"]["enrolled"] is False and o["standing"]["voiceprint"] == "not_granted"
    vs = VaultSession(); assert not Vault(vs).has("u-budi"); vs.close()
    assert ("voiceprint.deleted", "person:u-budi") in audit_actions()
    assert c.post(f"{P}/consents/voiceprint/grant").status_code == 422
    assert c.post(f"{P}/consents/apa-saja/withdraw").status_code == 404


def test_delete_voiceprint_endpoint(me):
    o = me("u-budi").delete(f"{P}/voiceprint").json()
    assert o["voiceprint"]["enrolled"] is False and o["standing"]["voiceprint"] == "not_granted"


def test_pause_excludes_from_identification_in_pipeline(client, env):
    """Ps. 11: setelah dijeda, pipeline tidak mencocokkan Rina walau voiceprint & consent ada."""
    from mindminutes_engine.api import create_app
    from mindminutes_engine.security import issue_user_token
    with session_scope() as s:
        tok = issue_user_token(s, "u-rina")[1]
    rina = TestClient(create_app(), headers={"Authorization": f"Bearer {tok}"})
    _enroll("u-rina", 300)
    assert rina.post(f"{P}/voiceprint/pause").json()["voiceprint"]["paused"] is True
    p = {x["displayName"]: x["voiceprintActive"] for x in client.get("/v1/meetings/m-ops/participants").json()}
    assert p["Rina Wulandari"] is False  # perekam juga melihat status jeda
    client.post("/v1/meetings/m-ops/consents/verbal", files={"clip": ("c.webm", b"k", "audio/webm")},
                data={"participantIds": json.dumps(["g-1"]), "noticeVersion": "v1.2"})
    rid = client.post("/v1/meetings/m-ops/recordings").json()["recordingId"]
    # Audio identik dengan test_pipeline_identifies_clusters_only_with_consent (di sana Rina DIKENALI) → beda satu-satunya: jeda.
    audio = tone_wav([(4.0, 300), (2.0, 0), (4.0, 1200), (2.0, 0), (3.0, 300)])
    client.put(f"/v1/recordings/{rid}/chunks/0", content=audio, headers={"Content-Type": "audio/wav"})
    client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 1})
    assert run_one(Providers(FakeASR(["a", "b", "c"]), ToneEmbedder()))
    seg = client.get("/v1/meetings/m-ops/transcript").json()
    assert all(s["identitySource"] != "voiceprint" for s in seg)
    assert rina.post(f"{P}/voiceprint/resume").json()["voiceprint"]["paused"] is False
    vs = VaultSession(); assert Vault(vs).has("u-rina"); vs.close()  # jeda ≠ hapus


def test_receipt_only_for_own_consent(me):
    o = me("u-budi").get(P).json()
    cid = o["consents"][0]["id"]
    r = me("u-budi").get(f"{P}/consents/{cid}/receipt")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    body = r.json()
    assert body["format"] == "mindminutes.consent-receipt.v1" and body["subject"]["personId"] == "u-budi"
    assert me("u-rina").get(f"{P}/consents/{cid}/receipt").status_code == 404


def test_export_contains_only_my_utterances_and_no_biometric_vector(me):
    r = me("u-budi").get(f"{P}/export")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    body = r.json()
    raw = r.text
    assert body["format"] == "mindminutes.export.v1" and body["subject"]["personId"] == "u-budi"
    mk = next(m for m in body["meetings"] if m["meetingId"] == "m-ops-kemarin")
    assert len(mk["mySegments"]) == 2
    assert "volume linehaul Surabaya naik" not in raw  # ucapan Rina tidak ikut
    assert "vector" not in json.dumps(body["voiceprint"]).lower().replace("vektor", "") and body["voiceprint"]["enrolled"] is True
    assert ("privacy.exported", "person:u-budi") in audit_actions()


def test_data_request_sla_and_dpo_resolution(me):
    from mindminutes_engine.cli import main
    c = me("u-budi")
    assert c.post(f"{P}/requests", json={"kind": "erasure", "details": "terlalu pendek"[:5]}).status_code == 422
    assert c.post(f"{P}/requests", json={"kind": "erasure", "meetingId": "m-sla", "details": "Mohon hapus ucapan saya."}).status_code == 422
    r = c.post(f"{P}/requests", json={"kind": "erasure", "meetingId": "m-ops-kemarin", "details": "Mohon hapus ucapan saya di menit 13."})
    assert r.status_code == 201
    d = r.json()
    hours = (datetime.fromisoformat(d["dueAt"]) - datetime.fromisoformat(d["createdAt"])).total_seconds() / 3600
    assert hours == 72 and d["status"] == "open" and d["meetingTitle"].startswith("Rapat Operasional")
    assert main(["dsr-resolve", d["id"], "--status", "done", "--note", "Ucapan dihapus dari transkrip."]) == 0
    req = c.get(P).json()["requests"][0]
    assert req["status"] == "done" and req["resolution"] == "Ucapan dihapus dari transkrip." and req["resolvedAt"]


def test_access_log_shows_who_played_my_audio(me):
    me("u-rina").get("/v1/review/meetings/m-ops-kemarin/audio", params={"start": 13, "end": 17})
    log = me("u-budi").get(f"{P}/access-log").json()
    played = [e for e in log if e["action"] == "audio.played"]
    assert played and played[0]["actor"] == "Rina Wulandari" and played[0]["meetingTitle"].startswith("Rapat Operasional")
    assert played[0]["detail"] == {"start": 13.0, "end": 17.0}
    assert not [e for e in me("u-dewi").get(f"{P}/access-log").json() if e["action"] == "audio.played"]  # Dewi tidak hadir


def test_not_me_moves_out_of_my_segments(me):
    c = me("u-budi")
    sid = c.get(f"{P}/meetings/m-ops-kemarin/segments").json()[0]["id"]
    assert c.post(f"/v1/review/segments/{sid}/not-me").status_code == 204
    mk = next(m for m in c.get(P).json()["meetings"] if m["meetingId"] == "m-ops-kemarin")
    assert mk["mySegments"] == 1 and mk["notMeReported"] == 1
