"""Pemeriksa kualitas rekaman sidik suara (enrollment). Kelas L (D-006): logika DSP + embedding lokal yang sama dengan pipeline.

Urutan cek (alasan pertama yang gagal dikembalikan, supaya pesan ke pengguna spesifik):
  too_short/too_long → clipping → too_quiet → too_little_speech → too_noisy → background_voices → multiple_voices → ok

`ambient` = sampel ~3 dtk saat pengguna diam sebelum membaca. Ucapan di sampel itu = ada orang lain bicara di sekitar.
Kalibrasi: suara latar ~12 dB di bawah pendaftar mencemari sidik suara (cos ke suara latar naik sampai 0,67);
pada ~20 dB pengaruhnya setara kemiripan alami antar-orang, jadi obrolan samar tidak ditolak (ambang 18 dB, p90 frame).

Ambang default dikalibrasi dengan LibriVox-Indonesia + WeSpeaker ResNet34-LM (experiments/enrollment_quality.py,
hasil di docs/engine/02-hasil-eksperimen.md bagian F). Kalibrasi ulang dengan rekaman kantor nyata saat PoC.
Audio TIDAK disimpan: fungsi ini hanya membaca array di memori.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import combinations

import numpy as np

from .pipeline.audio import SR, vad
from .pipeline.providers import EmbeddingProvider
from .pipeline.run import embed_for_enrollment


@dataclass(frozen=True)
class Thresholds:
    min_total_s: float = 15.0
    max_total_s: float = 75.0
    min_speech_s: float = 10.0
    min_level_db: float = -40.0      # persentil 90 level frame (dBFS)
    max_clip_ratio: float = 0.005    # porsi sampel |x| ≥ 0.99
    min_snr_db: float = 15.0         # persentil 90 − persentil 10 level frame
    min_ambient_s: float = 2.0       # sampel hening minimum (bila diwajibkan)
    background_rel_db: float = 18.0  # ucapan di sampel hening yang < 18 dB di bawah pendaftar → tolak
    min_consistency: float = 0.60    # cos minimum antar-sepertiga ucapan (lebih rendah → kemungkinan >1 suara)
    max_similarity_other: float = 0.75  # cos maksimum ke sidik suara orang lain (lebih tinggi → tolak)


DEFAULT = Thresholds()


@dataclass
class Quality:
    ok: bool
    reason: str | None
    duration_s: float
    speech_s: float = 0.0
    level_db: float = -120.0
    noise_db: float = -120.0
    snr_db: float = 0.0
    clip_ratio: float = 0.0
    consistency: float | None = None
    ambient_speech_s: float | None = None
    ambient_level_db: float | None = None

    def metrics(self) -> dict:
        d = asdict(self)
        d.pop("ok"); d.pop("reason")
        return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in d.items()}


def frame_db(x: np.ndarray, frame: int = SR * 30 // 1000) -> np.ndarray:
    n = len(x) // frame
    if n == 0:
        return np.array([-120.0])
    f = x[: n * frame].reshape(n, frame)
    return 20 * np.log10(np.sqrt((f.astype(np.float64) ** 2).mean(axis=1)) + 1e-9)


def _cos(a: np.ndarray, b: np.ndarray) -> float:
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


def consistency(speech: np.ndarray, embedder: EmbeddingProvider, parts: int = 3) -> float:
    """Cos minimum antar bagian ucapan. Satu orang → tinggi; dua orang bergantian → rendah."""
    n = len(speech) // parts
    embs = [embedder.embed(speech[i * n:(i + 1) * n]) for i in range(parts)]
    return min(_cos(a, b) for a, b in combinations(embs, 2))


def assess(x: np.ndarray, embedder: EmbeddingProvider, *, ambient: np.ndarray | None = None, prefer_silero: bool = True,
           th: Thresholds = DEFAULT) -> tuple[Quality, np.ndarray | None]:
    dur = len(x) / SR
    q = Quality(ok=False, reason=None, duration_s=dur)
    if dur < th.min_total_s:
        q.reason = "too_short"
        return q, None
    if dur > th.max_total_s:
        q.reason = "too_long"
        return q, None
    q.clip_ratio = float(np.mean(np.abs(x) >= 0.99))
    dbs = np.sort(frame_db(x))
    q.level_db = float(np.percentile(dbs, 90))
    q.noise_db = float(np.percentile(dbs, 10))
    q.snr_db = q.level_db - q.noise_db
    segs = vad(x, prefer_silero=prefer_silero)
    speech = np.concatenate([x[int(s * SR):int(e * SR)] for s, e in segs]) if segs else np.zeros(0, np.float32)
    q.speech_s = len(speech) / SR
    if q.clip_ratio > th.max_clip_ratio:
        q.reason = "clipping"
    elif q.level_db < th.min_level_db:
        q.reason = "too_quiet"
    elif q.speech_s < th.min_speech_s:
        q.reason = "too_little_speech"
    elif q.snr_db < th.min_snr_db:
        q.reason = "too_noisy"
    if q.reason:
        return q, None
    if ambient is not None:
        if len(ambient) < th.min_ambient_s * SR:
            q.reason = "ambient_missing"
            return q, None
        amb_segs = vad(ambient, prefer_silero=prefer_silero)
        q.ambient_speech_s = sum(e - s for s, e in amb_segs)
        q.ambient_level_db = float(np.percentile(frame_db(ambient), 90))
        if q.ambient_speech_s >= 0.5 and q.ambient_level_db >= q.level_db - th.background_rel_db:
            q.reason = "background_voices"
            return q, None
        if float(np.percentile(frame_db(ambient), 50)) >= q.level_db - th.min_snr_db:
            q.reason = "too_noisy"
            return q, None
    q.consistency = consistency(speech, embedder)
    if q.consistency < th.min_consistency:
        q.reason = "multiple_voices"
        return q, None
    q.ok = True
    return q, embed_for_enrollment(speech, embedder)
