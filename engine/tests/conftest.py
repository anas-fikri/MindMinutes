import io
import wave

import numpy as np
import pytest
from fastapi.testclient import TestClient

from mindminutes_engine.config import Settings, override_settings


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("MM_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MM_PUBLIC_BASE_URL", "http://testserver")
    monkeypatch.setenv("MM_VAD", "energy")  # audio tes = nada sintetis; Silero (benar) tidak menganggapnya ucapan
    monkeypatch.setenv("MM_SCRYPT_LOG_N", "12")  # tes cepat; produksi 17 (OWASP)
    monkeypatch.setenv("MM_ALLOW_USER_TOKENS", "1")  # tes API memakai token PoC; default produksi = mati
    for k in ("MM_DATABASE_URL", "MM_VAULT_DATABASE_URL", "MM_ASR", "MM_WESPEAKER_ONNX"):
        monkeypatch.delenv(k, raising=False)
    override_settings(Settings())
    from mindminutes_engine.db import create_all, session_scope
    from mindminutes_engine.seed import seed_demo
    from mindminutes_engine.security import pair_device
    from mindminutes_engine.models import Room
    create_all()
    with session_scope() as s:
        seed_demo(s)
        s.add(Room(id="room-lain", name="Ruang Lain"))
        s.flush()
        _, token = pair_device(s, "room-merapi-3", "tablet tes")
        _, other = pair_device(s, "room-lain", "tablet lain")
    return {"token": token, "other": other, "data": tmp_path / "data"}


@pytest.fixture()
def client(env):
    from mindminutes_engine.api import create_app
    c = TestClient(create_app())
    c.headers["Authorization"] = f"Bearer {env['token']}"
    return c


def tone_wav(pattern: list[tuple[float, float]], sr: int = 16000) -> bytes:
    """pattern: [(detik, frekuensi Hz atau 0 = hening)] → WAV PCM16 mono."""
    parts = []
    for dur, f in pattern:
        t = np.arange(int(dur * sr)) / sr
        parts.append(0.3 * np.sin(2 * np.pi * f * t) if f else np.zeros_like(t))
    x = (np.concatenate(parts) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x.tobytes())
    return buf.getvalue()


class ToneEmbedder:
    """Embedder palsu: spektrum 32 pita → nada berbeda = 'pembicara' berbeda. Tanpa model."""
    name = "tone-test"

    def embed(self, audio):
        spec = np.abs(np.fft.rfft(audio, n=4096))[:2048]
        bands = spec.reshape(32, -1).sum(axis=1)
        return bands / (np.linalg.norm(bands) + 1e-12)
