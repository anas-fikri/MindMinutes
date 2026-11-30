"""Shared helpers for MindMinutes engine experiments.

Audio is always mono float32 at 16 kHz unless stated otherwise.
Simulated far-field = synthetic room impulse response (exponential-decay
noise tail + direct path) followed by additive noise at a target SNR.
This is an approximation of a distant room microphone, not a substitute
for real recordings.
"""
from __future__ import annotations

import re
import numpy as np
from scipy.signal import fftconvolve, lfilter

SR = 16000

# name -> (rt60_s, drr_db, noise_kind, snr_db)
CONDITIONS = {
    "clean": None,
    "farfield": (0.6, 0.0, "pink", 15.0),        # speakerphone/meja, ruangan biasa
    "farfield_hard": (0.9, -3.0, "babble", 5.0),  # ruangan bergema + suara orang lain
}


def synth_rir(rt60: float, drr_db: float, rng: np.random.Generator, sr: int = SR) -> np.ndarray:
    n = int(rt60 * sr)
    t = np.arange(n) / sr
    tail = rng.standard_normal(n) * np.exp(-6.908 * t / rt60)  # -60 dB at rt60
    tail[: int(0.0025 * sr)] = 0.0  # small gap after direct path
    tail_energy = np.sum(tail**2)
    target_tail_energy = 10 ** (-drr_db / 10.0)  # direct energy = 1
    tail *= np.sqrt(target_tail_energy / max(tail_energy, 1e-12))
    rir = tail
    rir[0] = 1.0
    return rir.astype(np.float32)


def pink_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    # Paul Kellet's economy filter approximation of 1/f noise
    white = rng.standard_normal(n)
    b = [0.049922035, -0.095993537, 0.050612699, -0.004408786]
    a = [1, -2.494956002, 2.017265875, -0.522189400]
    return lfilter(b, a, white).astype(np.float32)


def add_at_snr(signal: np.ndarray, noise: np.ndarray, snr_db: float) -> np.ndarray:
    if len(noise) < len(signal):
        reps = int(np.ceil(len(signal) / len(noise)))
        noise = np.tile(noise, reps)
    noise = noise[: len(signal)]
    ps = np.mean(signal**2) + 1e-12
    pn = np.mean(noise**2) + 1e-12
    scale = np.sqrt(ps / (pn * 10 ** (snr_db / 10.0)))
    return (signal + scale * noise).astype(np.float32)


def degrade(x: np.ndarray, condition: str, rng: np.random.Generator,
            babble_pool: list[np.ndarray] | None = None) -> np.ndarray:
    spec = CONDITIONS[condition]
    if spec is None:
        return x.astype(np.float32)
    rt60, drr, kind, snr = spec
    y = fftconvolve(x, synth_rir(rt60, drr, rng))[: len(x)]
    if kind == "pink":
        noise = pink_noise(len(y), rng)
    elif kind == "babble":
        assert babble_pool, "babble needs other speakers' audio"
        noise = np.zeros(len(y), dtype=np.float32)
        for _ in range(4):
            src = babble_pool[rng.integers(len(babble_pool))]
            if len(src) < len(y):
                src = np.tile(src, int(np.ceil(len(y) / len(src))))
            off = rng.integers(0, len(src) - len(y) + 1)
            seg = src[off: off + len(y)]
            seg = fftconvolve(seg, synth_rir(rt60, drr, rng))[: len(y)]
            noise += seg / (np.std(seg) + 1e-9)
    else:
        raise ValueError(kind)
    y = add_at_snr(y, noise, snr)
    peak = np.max(np.abs(y)) + 1e-9
    return (y / peak * 0.9).astype(np.float32) if peak > 1.0 else y.astype(np.float32)


_PUNCT = re.compile(r"[^\w\s]", flags=re.UNICODE)


def normalize_text(s: str) -> str:
    s = s.lower().replace("-", " ")
    s = _PUNCT.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


class SpeakerEmbedder:
    """WeSpeaker ResNet34-LM (VoxCeleb) ONNX + Kaldi fbank front-end."""

    def __init__(self, onnx_path: str, threads: int = 4):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads
        self.sess = ort.InferenceSession(onnx_path, so, providers=["CPUExecutionProvider"])
        self.inp = self.sess.get_inputs()[0].name

    @staticmethod
    def fbank(wav: np.ndarray) -> np.ndarray:
        import kaldi_native_fbank as knf
        opts = knf.FbankOptions()
        opts.frame_opts.dither = 0.0
        opts.frame_opts.samp_freq = SR
        opts.frame_opts.frame_length_ms = 25.0
        opts.frame_opts.frame_shift_ms = 10.0
        opts.frame_opts.window_type = "hamming"
        opts.mel_opts.num_bins = 80
        opts.energy_floor = 0.0
        fb = knf.OnlineFbank(opts)
        fb.accept_waveform(SR, (wav * 32768.0).astype(np.float32).tolist())
        fb.input_finished()
        feats = np.stack([fb.get_frame(i) for i in range(fb.num_frames_ready)])
        return (feats - feats.mean(axis=0, keepdims=True)).astype(np.float32)

    def __call__(self, wav: np.ndarray) -> np.ndarray:
        feats = self.fbank(wav)
        emb = self.sess.run(None, {self.inp: feats[None]})[0][0]
        return emb / (np.linalg.norm(emb) + 1e-12)
