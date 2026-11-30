"""Decode & VAD. Potongan MediaRecorder (webm/opus) adalah fragmen satu stream: digabung urut lalu di-decode sekali."""
from __future__ import annotations

import io
import wave

import numpy as np

SR = 16000


def _resample(x: np.ndarray, sr: int) -> np.ndarray:
    if sr == SR or len(x) == 0:
        return x.astype(np.float32)
    n = int(round(len(x) * SR / sr))
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def decode_wav(data: bytes) -> np.ndarray:
    with wave.open(io.BytesIO(data)) as w:
        sw, ch, sr = w.getsampwidth(), w.getnchannels(), w.getframerate()
        raw = w.readframes(w.getnframes())
    dtype = {1: np.uint8, 2: np.int16, 4: np.int32}[sw]
    x = np.frombuffer(raw, dtype=dtype).astype(np.float32)
    x = (x - 128) / 128 if sw == 1 else x / float(np.iinfo(dtype).max)
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return _resample(x, sr)


def decode_any(data: bytes) -> np.ndarray:
    if data[:4] == b"RIFF":
        return decode_wav(data)
    import av  # extra [audio]
    out: list[np.ndarray] = []
    with av.open(io.BytesIO(data), mode="r") as container:
        res = av.AudioResampler(format="s16", layout="mono", rate=SR)
        for frame in container.decode(audio=0):
            for f in res.resample(frame):
                out.append(f.to_ndarray().reshape(-1))
        for f in res.resample(None):
            out.append(f.to_ndarray().reshape(-1))
    return (np.concatenate(out).astype(np.float32) / 32768.0) if out else np.zeros(0, np.float32)


def assemble(chunks: list[bytes]) -> np.ndarray:
    if not chunks:
        return np.zeros(0, np.float32)
    if chunks[0][:4] == b"RIFF":  # tes/unggahan WAV per potongan
        return np.concatenate([decode_wav(c) for c in chunks])
    return decode_any(b"".join(chunks))


def vad(x: np.ndarray, *, prefer_silero: bool = True) -> list[tuple[float, float]]:
    """Segmen ucapan (detik). Silero (ONNX, lokal) bila tersedia; jika tidak, VAD energi (logika)."""
    if prefer_silero:
        try:
            from faster_whisper.vad import VadOptions, get_speech_timestamps
            opts = VadOptions(min_silence_duration_ms=300, speech_pad_ms=60, min_speech_duration_ms=200)
            return [(s["start"] / SR, s["end"] / SR) for s in get_speech_timestamps(x, opts)]
        except ImportError:
            pass
    return energy_vad(x)


def energy_vad(x: np.ndarray, frame_ms: int = 30, min_speech_s: float = 0.25, merge_gap_s: float = 0.3) -> list[tuple[float, float]]:
    hop = SR * frame_ms // 1000
    if len(x) < hop:
        return []
    frames = x[: len(x) // hop * hop].reshape(-1, hop)
    db = 20 * np.log10(np.sqrt((frames ** 2).mean(axis=1)) + 1e-9)
    floor = np.percentile(db, 10)
    thr = max(floor + 10.0, -50.0)
    active = db > thr
    segs: list[tuple[float, float]] = []
    start = None
    for i, a in enumerate(active):
        if a and start is None:
            start = i
        elif not a and start is not None:
            segs.append((start * frame_ms / 1000, i * frame_ms / 1000)); start = None
    if start is not None:
        segs.append((start * frame_ms / 1000, len(active) * frame_ms / 1000))
    merged: list[tuple[float, float]] = []
    for s, e in segs:
        if merged and s - merged[-1][1] < merge_gap_s:
            merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))
    return [(s, e) for s, e in merged if e - s >= min_speech_s]
