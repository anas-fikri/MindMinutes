"""Adapter model lokal (kelas P, D-006). Semua offline; tidak ada panggilan jaringan saat inferensi.

ASRProvider:       transcribe(audio, context) -> (text, AsrSignals)
EmbeddingProvider: embed(audio) -> unit vector
"""
from __future__ import annotations

from typing import Protocol

import numpy as np

from ..rules import AsrSignals
from .audio import SR


class ASRProvider(Protocol):
    name: str
    def transcribe(self, audio: np.ndarray, context: str) -> tuple[str, AsrSignals]: ...


class EmbeddingProvider(Protocol):
    name: str
    def embed(self, audio: np.ndarray) -> np.ndarray: ...


class FakeASR:
    """Untuk tes & integrasi tanpa model. Opsional: skrip teks berurutan."""
    name = "fake"

    def __init__(self, script: list[str] | None = None):
        self.script = list(script or [])

    def transcribe(self, audio: np.ndarray, context: str) -> tuple[str, AsrSignals]:
        if self.script:
            return self.script.pop(0), AsrSignals()
        return f"[ucapan {len(audio) / SR:.1f} dtk]", AsrSignals()


class WhisperASR:
    """faster-whisper. Bahasa DIPAKSA 'id' (deteksi otomatis salah mengira Indonesia sebagai Melayu/Spanyol)."""
    name = "whisper"

    def __init__(self, model: str = "large-v3-turbo", threads: int = 4):
        from faster_whisper import WhisperModel
        self.model = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=threads)

    def transcribe(self, audio: np.ndarray, context: str) -> tuple[str, AsrSignals]:
        segs, _ = self.model.transcribe(audio, language="id", beam_size=5, vad_filter=False,
                                        condition_on_previous_text=False, hotwords=context or None)
        segs = list(segs)
        if not segs:
            return "", AsrSignals()
        return (" ".join(s.text.strip() for s in segs),
                AsrSignals(avg_logprob=float(np.mean([s.avg_logprob for s in segs])),
                           no_speech_prob=float(np.max([s.no_speech_prob for s in segs])),
                           compression_ratio=float(np.max([s.compression_ratio for s in segs]))))


class QwenASR:
    """Qwen3-ASR-1.7B (Apache-2.0). ASR utama: lebih tahan mic jauh. Bahasa dipaksa 'Indonesian'."""
    name = "qwen"

    def __init__(self, model: str = "Qwen/Qwen3-ASR-1.7B", threads: int = 4):
        import torch
        from qwen_asr import Qwen3ASRModel
        torch.set_num_threads(threads)
        self.model = Qwen3ASRModel.from_pretrained(model, dtype=torch.float32, device_map="cpu", max_inference_batch_size=1, max_new_tokens=448)

    def transcribe(self, audio: np.ndarray, context: str) -> tuple[str, AsrSignals]:
        return self.model.transcribe(audio=(audio, SR), context=context, language="Indonesian")[0].text, AsrSignals()


class WeSpeakerEmbedder:
    """WeSpeaker ResNet34-LM (CC BY 4.0) via onnxruntime + fbank Kaldi."""
    name = "wespeaker-resnet34-lm"

    def __init__(self, onnx_path: str, threads: int = 4):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads
        self.sess = ort.InferenceSession(onnx_path, so, providers=["CPUExecutionProvider"])
        self.inp = self.sess.get_inputs()[0].name

    def embed(self, audio: np.ndarray) -> np.ndarray:
        import kaldi_native_fbank as knf
        opts = knf.FbankOptions()
        opts.frame_opts.dither = 0.0
        opts.frame_opts.samp_freq = SR
        opts.frame_opts.window_type = "hamming"
        opts.mel_opts.num_bins = 80
        opts.energy_floor = 0.0
        fb = knf.OnlineFbank(opts)
        fb.accept_waveform(SR, (audio * 32768.0).astype(np.float32).tolist())
        fb.input_finished()
        feats = np.stack([fb.get_frame(i) for i in range(fb.num_frames_ready)]).astype(np.float32)
        feats -= feats.mean(axis=0, keepdims=True)
        e = self.sess.run(None, {self.inp: feats[None]})[0][0]
        return e / (np.linalg.norm(e) + 1e-12)


def make_asr(kind: str, model: str = "") -> ASRProvider:
    if kind == "whisper":
        return WhisperASR(model or "large-v3-turbo")
    if kind == "qwen":
        return QwenASR(model or "Qwen/Qwen3-ASR-1.7B")
    return FakeASR()


def make_embedder(onnx_path: str) -> EmbeddingProvider | None:
    if not onnx_path:
        return None
    try:
        return WeSpeakerEmbedder(onnx_path)
    except Exception:
        return None
