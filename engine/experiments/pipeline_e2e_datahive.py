"""Smoke test end-to-end engine dengan model lokal sungguhan pada percakapan nyata Bahasa Indonesia.

Data: DataHive Indonesian Conversations (CC BY 4.0), satu percakapan asal Indonesia, channel L/R = 2 pembicara.
- Voiceprint di-enroll dari ±30 dtk ucapan bersih masing-masing channel (dipetakan ke 2 orang demo fiktif).
- Rapat "direkam" sebagai mono mix (simulasi 1 mic) → dipotong 5 dtk → diunggah lewat API seperti perekam.
- Worker: VAD → diarization (embedding-cluster) → identifikasi vault → Whisper (id) → rule engine.
- Akurasi atribusi nama diukur per segmen terhadap channel yang dominan (ground truth).

Usage:
  MM_WESPEAKER_ONNX=model.onnx python experiments/pipeline_e2e_datahive.py --mp3 id_000003.mp3 --start 60 --seconds 120
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import tempfile
import time
import wave

import numpy as np


def wav_bytes(x: np.ndarray, sr: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mp3", required=True)
    ap.add_argument("--start", type=float, default=60)
    ap.add_argument("--seconds", type=float, default=120)
    ap.add_argument("--asr", default="whisper")
    a = ap.parse_args()
    os.environ.setdefault("MM_DATA_DIR", tempfile.mkdtemp(prefix="mm-e2e-"))
    os.environ["MM_ASR"] = a.asr

    from faster_whisper.audio import decode_audio
    from fastapi.testclient import TestClient
    from mindminutes_engine.api import create_app
    from mindminutes_engine.config import get_settings
    from mindminutes_engine.db import SessionLocal, VaultSession, create_all, session_scope
    from mindminutes_engine.models import Meeting, Participant
    from mindminutes_engine.pipeline.audio import vad
    from mindminutes_engine.pipeline.providers import make_asr, make_embedder
    from mindminutes_engine.pipeline.run import Providers, embed_for_enrollment
    from mindminutes_engine.seed import seed_demo
    from mindminutes_engine.security import pair_device
    from mindminutes_engine.vault import Vault
    from mindminutes_engine.worker import run_one

    sr = 16000
    L, R = decode_audio(a.mp3, sampling_rate=sr, split_stereo=True)
    s0, s1 = int(a.start * sr), int((a.start + a.seconds) * sr)
    seg_l, seg_r = L[s0:s1], R[s0:s1]
    mono = (seg_l + seg_r) / 2

    emb = make_embedder(get_settings().wespeaker_onnx)
    if emb is None:
        print("set MM_WESPEAKER_ONNX", file=sys.stderr); return 2

    def clean_enroll_audio(ch: np.ndarray, other: np.ndarray) -> np.ndarray:  # 30 dtk ucapan tanpa overlap, DI LUAR potongan rapat
        pieces, tot = [], 0
        for st, en in vad(ch):
            o = other[int(st * sr):int(en * sr)]
            if np.sqrt(np.mean(o ** 2) + 1e-12) > 0.01:
                continue
            pieces.append(ch[int(st * sr):int(en * sr)]); tot += en - st
            if tot >= 30:
                break
        return np.concatenate(pieces)

    create_all()
    with session_scope() as s:
        seed_demo(s)
        _, token = pair_device(s, "room-merapi-3", "e2e")
        m = Meeting(id="m-e2e", room_id="room-merapi-3", title="Smoke test percakapan nyata", starts_at=s.get(Meeting, "m-ops").starts_at)
        m.participants += [Participant(person_id="u-rina", display_name="Rina Wulandari", kind="employee"),
                           Participant(person_id="u-budi", display_name="Budi Santoso", kind="employee")]
        s.add(m)
    vs = VaultSession()
    Vault(vs).enroll("u-rina", embed_for_enrollment(clean_enroll_audio(L[:s0], R[:s0]), emb), emb.name)
    Vault(vs).enroll("u-budi", embed_for_enrollment(clean_enroll_audio(R[:s0], L[:s0]), emb), emb.name)
    vs.commit(); vs.close()

    c = TestClient(create_app()); c.headers["Authorization"] = f"Bearer {token}"
    rid = c.post("/v1/meetings/m-e2e/recordings").json()["recordingId"]
    step = 5 * sr
    n = 0
    for i in range(0, len(mono), step):
        assert c.put(f"/v1/recordings/{rid}/chunks/{n}", content=wav_bytes(mono[i:i + step]), headers={"Content-Type": "audio/wav"}).status_code == 204
        n += 1
    c.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": n})

    t0 = time.time()
    assert run_one(Providers(make_asr(a.asr), emb))
    elapsed = time.time() - t0
    segs = c.get("/v1/meetings/m-e2e/transcript").json()

    # ground truth per segmen: channel dengan energi lebih besar
    truth = {"Rina Wulandari": 0, "Budi Santoso": 1}
    judged = correct = named = 0
    dur_named = dur_total = 0.0
    for sg in segs:
        a0, a1 = int(sg["start"] * sr), int(sg["end"] * sr)
        el, er = float(np.mean(seg_l[a0:a1] ** 2)), float(np.mean(seg_r[a0:a1] ** 2))
        if max(el, er) < 1e-6 or min(el, er) / max(el, er) > 0.5:
            continue  # campur/overlap kuat: tidak dinilai
        gt = 0 if el > er else 1
        judged += 1
        dur_total += sg["end"] - sg["start"]
        if sg["identitySource"] == "voiceprint":
            named += 1; dur_named += sg["end"] - sg["start"]
            correct += int(truth[sg["displayName"]] == gt)
    res = {"audio_s": round(len(mono) / sr, 1), "chunks": n, "processing_s": round(elapsed, 1), "rtf": round(elapsed / (len(mono) / sr), 2),
           "segments": len(segs), "segments_judged": judged, "segments_named": named,
           "named_correct": correct, "name_precision": round(correct / named, 3) if named else None,
           "share_speech_named": round(dur_named / dur_total, 3) if dur_total else None,
           "clusters": sorted({s["clusterId"] for s in segs}), "names": sorted({s["displayName"] for s in segs})}
    print(json.dumps(res, ensure_ascii=False, indent=1))
    print("contoh 3 segmen pertama:")
    for sg in segs[:3]:
        print(f"  {sg['start']:6.1f}s {sg['displayName']} [{sg['identitySource']}]: {sg['text'][:70]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
