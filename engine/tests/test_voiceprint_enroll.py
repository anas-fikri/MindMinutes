"""Wizard sidik suara: POST /v1/privacy/voiceprint/enroll (persetujuan, kualitas, privasi audio, batas percobaan)."""
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from mindminutes_engine.api.privacy import _UNSET, set_enrollment_embedder
from mindminutes_engine.db import SessionLocal, VaultSession, session_scope
from mindminutes_engine.models import AuditEvent, ConsentRecord, Person
from mindminutes_engine.vault import Vault, Voiceprint

from .conftest import ToneEmbedder, tone_wav

P = "/v1/privacy"
ONE_VOICE = [(4.0, 300), (0.6, 0), (4.0, 300), (0.6, 0)] * 3          # ~26 dtk, satu "suara" (nada 300 Hz) + jeda
TWO_VOICES = [(4.0, 300), (0.6, 0)] * 2 + [(4.0, 1200), (0.6, 0)] * 4   # bergantian: 300 Hz lalu 1200 Hz
SILENCE = [(3.0, 0)]


@pytest.fixture()
def me(env):
    from mindminutes_engine.api import create_app
    from mindminutes_engine.security import issue_user_token
    with session_scope() as s:
        tok = {p: issue_user_token(s, p)[1] for p in ("u-rina", "u-andi", "u-budi")}
    set_enrollment_embedder(ToneEmbedder())
    app = create_app()
    yield lambda p: TestClient(app, headers={"Authorization": f"Bearer {tok[p]}"})
    set_enrollment_embedder(_UNSET)


def enroll(c, audio, ambient=None, consent="granted", notice="v1.2"):
    files = {"audio": ("rekaman.wav", audio, "audio/wav"), "ambient": ("hening.wav", ambient or tone_wav(SILENCE), "audio/wav")}
    return c.post(f"{P}/voiceprint/enroll", files=files, data={"consent": consent, "noticeVersion": notice})


def actions(name):
    s = SessionLocal()
    try:
        return [e.detail for e in s.scalars(select(AuditEvent).where(AuditEvent.action == name))]
    finally:
        s.close()


def test_overview_reports_availability(me):
    vp = me("u-andi").get(P).json()["voiceprint"]
    assert vp["enrollAvailable"] is True and vp["noticeVersion"] == "v1.2" and vp["enrolled"] is False


def test_unavailable_without_local_model(me):
    set_enrollment_embedder(None)
    assert me("u-andi").get(P).json()["voiceprint"]["enrollAvailable"] is False
    r = enroll(me("u-andi"), tone_wav(ONE_VOICE))
    assert r.status_code == 503 and r.json()["reason"] == "voiceprint_unavailable"


def test_success_records_consent_first_then_enrolls_without_storing_audio(me, env):
    before = {p for p in env["data"].rglob("*") if p.is_file()}
    c = me("u-andi")  # seed: Andi belum pernah setuju sidik suara
    r = enroll(c, tone_wav(ONE_VOICE))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["overview"]["voiceprint"]["enrolled"] is True and body["overview"]["standing"]["voiceprint"] == "granted"
    q = body["quality"]
    assert q["consistency"] > 0.99 and q["speech_s"] >= 10 and q["ambient_speech_s"] == 0
    s = SessionLocal()
    rec = s.scalars(select(ConsentRecord).where(ConsentRecord.subject_key == "person:u-andi", ConsentRecord.purpose == "voiceprint")).one()
    assert rec.granted and rec.channel == "app" and rec.notice_version == "v1.2"
    order = [e.action for e in s.scalars(select(AuditEvent).where(AuditEvent.resource == "person:u-andi").order_by(AuditEvent.id))]
    assert order.index("consent.granted") < order.index("voiceprint.enrolled")  # persetujuan dicatat sebelum biometrik diproses
    s.close()
    assert actions("voiceprint.enrolled")[0]["model"] == "tone-test" and "speech_s" in actions("voiceprint.enrolled")[0]
    vs = VaultSession(); assert vs.get(Voiceprint, "u-andi").model == "tone-test"; vs.close()
    after = {p for p in env["data"].rglob("*") if p.is_file()}
    new = {p.name for p in after - before}
    assert not any(n.endswith((".wav", ".webm", ".ogg", ".enc")) for n in new), new  # audio tidak pernah ditulis


@pytest.mark.parametrize("audio,ambient,reason", [
    (tone_wav([(8.0, 300)]), None, "too_short"),
    (tone_wav([(80.0, 300)]), None, "too_long"),
    (None, None, "too_quiet"),
    (None, None, "clipping"),
    (tone_wav(TWO_VOICES), None, "multiple_voices"),
    (tone_wav(ONE_VOICE), tone_wav([(0.8, 700), (0.4, 0), (0.8, 700), (0.4, 0), (0.6, 700)]), "background_voices"),
    (tone_wav(ONE_VOICE), tone_wav([(3.0, 700)]), "too_noisy"),  # dengung konstan = derau, bukan ucapan
    (tone_wav(ONE_VOICE), tone_wav([(1.0, 0)]), "ambient_missing"),
], ids=["pendek", "panjang", "pelan", "clipping", "dua-suara", "suara-latar", "dengung-konstan", "hening-terlalu-singkat"])
def test_quality_rejections_are_specific_and_audited(me, audio, ambient, reason):
    if reason == "too_quiet":
        audio = _scaled(ONE_VOICE, 0.002)
    if reason == "clipping":
        audio = _scaled(ONE_VOICE, 6.0)
    r = enroll(me("u-andi"), audio, ambient)
    assert r.status_code == 422 and r.json()["reason"] == reason, r.text
    assert actions("voiceprint.rejected")[-1]["reason"] == reason
    vs = VaultSession(); assert not Vault(vs).has("u-andi"); vs.close()


def _scaled(pattern, gain):
    import io
    import wave
    from mindminutes_engine.pipeline.audio import decode_wav
    x = np.clip(decode_wav(tone_wav(pattern)) * gain, -1, 1)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes((x * 32767).astype(np.int16).tobytes())
    return buf.getvalue()


def test_voice_of_already_enrolled_person_is_rejected_without_naming_them(me):
    assert enroll(me("u-budi"), tone_wav(ONE_VOICE)).status_code == 200
    r = enroll(me("u-andi"), tone_wav(ONE_VOICE))  # suara yang sama dengan sidik suara Budi
    assert r.status_code == 422 and r.json()["reason"] == "similar_to_other"
    assert "budi" not in r.text.lower()
    assert actions("voiceprint.rejected")[-1] == {"reason": "similar_to_other", "similarity": 1.0}


def test_consent_and_notice_required(me):
    assert enroll(me("u-andi"), tone_wav(ONE_VOICE), consent="").json()["reason"] == "consent_required"
    r = enroll(me("u-andi"), tone_wav(ONE_VOICE), notice="v1.0")
    assert r.status_code == 409 and r.json()["reason"] == "notice_outdated"
    s = SessionLocal()
    assert not list(s.scalars(select(ConsentRecord).where(ConsentRecord.subject_key == "person:u-andi", ConsentRecord.purpose == "voiceprint")))
    s.close()


def test_rate_limit_and_undecodable(me):
    c = me("u-andi")
    assert enroll(c, b"bukan audio").json()["reason"] == "undecodable"
    for _ in range(5):
        enroll(c, tone_wav([(8.0, 300)]))
    r = enroll(c, tone_wav(ONE_VOICE))
    assert r.status_code == 429 and r.json()["reason"] == "too_many_attempts"


def test_re_record_replaces_vector_and_unpauses(me):
    c = me("u-andi")
    assert enroll(c, tone_wav(ONE_VOICE)).status_code == 200
    c.post(f"{P}/voiceprint/pause")
    other = [(4.0, 500), (0.6, 0), (4.0, 500), (0.6, 0)] * 3
    r = enroll(c, tone_wav(other))
    assert r.status_code == 200 and r.json()["overview"]["voiceprint"]["paused"] is False
    assert actions("voiceprint.enrolled")[-1]["replaced"] is True
    with session_scope() as s:
        assert s.get(Person, "u-andi").voiceprint_paused_at is None


def test_csrf_applies_to_cookie_sessions(me):
    """Unggahan multipart memakai dependensi yang sama: sesi cookie wajib header + Origin (diuji umum di test_auth_oidc)."""
    from mindminutes_engine.api.privacy import router
    route = next(r for r in router.routes if r.path.endswith("/voiceprint/enroll"))
    assert any(d.call.__name__ == "current_user" for d in route.dependant.dependencies)
