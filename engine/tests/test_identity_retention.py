from datetime import timedelta

import numpy as np
from sqlalchemy import select

from mindminutes_engine.db import SessionLocal, VaultSession
from mindminutes_engine.models import Recording, Segment
from mindminutes_engine.pipeline.providers import FakeASR
from mindminutes_engine.pipeline.run import Providers, embed_for_enrollment
from mindminutes_engine.pipeline.audio import decode_wav
from mindminutes_engine.vault import Vault, Voiceprint
from mindminutes_engine.worker import purge_expired, run_one

from .conftest import ToneEmbedder, tone_wav


def test_vault_threshold_margin_and_encryption(env):
    vs = VaultSession()
    v = Vault(vs)
    a = np.array([1, 0, 0, 0], np.float32); b = np.array([0, 1, 0, 0], np.float32)
    v.enroll("u-a", a, "t"); v.enroll("u-b", b, "t"); vs.commit()
    raw = vs.get(Voiceprint, "u-a").vector_enc
    assert a.tobytes() not in raw  # terenkripsi
    assert v.match(np.array([0.9, 0.1, 0, 0]), ["u-a", "u-b"], 0.6, 0.08).person_id == "u-a"
    assert v.match(np.array([0.7, 0.7, 0, 0]), ["u-a", "u-b"], 0.6, 0.08).reason == "low_margin"  # suara mirip
    assert v.match(np.array([0, 0, 1, 0]), ["u-a", "u-b"], 0.6, 0.08).reason == "below_threshold"
    assert v.match(np.array([1, 0, 0, 0]), ["u-b"], 0.6, 0.08).person_id is None  # di luar roster → tidak dicocokkan
    vs.close()


def _enroll(person, freq):
    vs = VaultSession()
    vec = embed_for_enrollment(decode_wav(tone_wav([(6.0, freq)])), ToneEmbedder())
    Vault(vs).enroll(person, vec, "tone-test"); vs.commit(); vs.close()


def test_pipeline_identifies_clusters_only_with_consent(client):
    import json
    _enroll("u-rina", 300)   # consent voiceprint: ya
    _enroll("u-andi", 1200)  # consent voiceprint: TIDAK (seed) → tidak boleh dicocokkan walau ada voiceprint
    client.post("/v1/meetings/m-ops/consents/verbal", files={"clip": ("c.webm", b"k", "audio/webm")},
                data={"participantIds": json.dumps(["g-1"]), "noticeVersion": "v1.2"})
    rid = client.post("/v1/meetings/m-ops/recordings").json()["recordingId"]
    audio = tone_wav([(4.0, 300), (2.0, 0), (4.0, 1200), (2.0, 0), (3.0, 300)])
    client.put(f"/v1/recordings/{rid}/chunks/0", content=audio, headers={"Content-Type": "audio/wav"})
    client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 1})
    assert run_one(Providers(FakeASR(["a", "b", "c"]), ToneEmbedder()))
    seg = client.get("/v1/meetings/m-ops/transcript").json()
    assert [s["displayName"] for s in seg] == ["Rina Wulandari", "Pembicara 1", "Rina Wulandari"]
    assert seg[0]["identitySource"] == "voiceprint" and seg[1]["identitySource"] == "unknown"
    p = {x["displayName"]: x["voiceprintActive"] for x in client.get("/v1/meetings/m-ops/participants").json()}
    assert p["Rina Wulandari"] is True and p["Andi Pratama"] is False


def test_retention_purges_audio_after_window(client, env):
    import json
    client.post("/v1/meetings/m-ops/consents/verbal", files={"clip": ("c.webm", b"k", "audio/webm")},
                data={"participantIds": json.dumps(["g-1"]), "noticeVersion": "v1.2"})
    rid = client.post("/v1/meetings/m-ops/recordings").json()["recordingId"]
    client.put(f"/v1/recordings/{rid}/chunks/0", content=tone_wav([(1.0, 300)]), headers={"Content-Type": "audio/wav"})
    client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 1})
    s, vs = SessionLocal(), VaultSession()
    assert purge_expired(s, vs)["audio"] == 0  # belum lewat 30 hari
    rec = s.get(Recording, rid)
    rec.finished_at = rec.finished_at - timedelta(days=31)
    s.commit()
    assert purge_expired(s, vs)["audio"] == 1
    s.commit()
    assert not (env["data"] / "audio" / rid).exists()
    assert s.get(Recording, rid).audio_purged_at is not None
    s.close(); vs.close()
