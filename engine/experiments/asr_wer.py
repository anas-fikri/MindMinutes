"""Experiment A: ASR WER on Indonesian (FLEURS id_id test) — clean vs simulated far-field.

Backends: faster-whisper (default) or Qwen3-ASR (--backend qwen, needs the qwen-asr package + torch).

Usage:
  python asr_wer.py --parquet id_test.parquet --model large-v3-turbo --n 40 --out results/asr_turbo.json
  python asr_wer.py --backend qwen --model Qwen/Qwen3-ASR-1.7B --parquet id_test.parquet --out results/asr_qwen.json
"""
from __future__ import annotations

import argparse, io, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pyarrow.parquet as pq
import jiwer
import soundfile as sf
from scipy.signal import resample_poly
from common import CONDITIONS, SR, degrade, normalize_text


def decode_audio(buf, sampling_rate: int = SR) -> np.ndarray:
    x, sr = sf.read(buf, dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    return resample_poly(x, sampling_rate, sr).astype(np.float32) if sr != sampling_rate else x


def load_backend(backend: str, model: str, threads: int):
    if backend == "whisper":
        from faster_whisper import WhisperModel
        m = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=threads)

        def run(x):
            segs, _ = m.transcribe(x, language="id", beam_size=5, vad_filter=False,
                                   condition_on_previous_text=False)
            return " ".join(s.text for s in segs)
        return run
    if backend == "qwen":
        import torch
        from qwen_asr import Qwen3ASRModel
        torch.set_num_threads(threads)
        m = Qwen3ASRModel.from_pretrained(model, dtype=torch.float32, device_map="cpu",
                                          max_inference_batch_size=1, max_new_tokens=256)

        def run(x):
            return m.transcribe(audio=(x, SR), language="Indonesian")[0].text
        return run
    raise ValueError(backend)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet", required=True)
    ap.add_argument("--backend", default="whisper", choices=["whisper", "qwen"])
    ap.add_argument("--model", default="large-v3-turbo")
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--conditions", default=",".join(CONDITIONS))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    table = pq.read_table(a.parquet, columns=["id", "audio", "transcription"]).to_pylist()
    rng = np.random.default_rng(a.seed)
    idx = rng.choice(len(table), size=min(a.n, len(table)), replace=False)
    rows = [table[i] for i in idx]
    audios = [decode_audio(io.BytesIO(r["audio"]["bytes"]), sampling_rate=SR) for r in rows]
    babble_pool = [decode_audio(io.BytesIO(table[i]["audio"]["bytes"]), sampling_rate=SR)
                   for i in rng.choice(len(table), 20, replace=False) if i not in set(idx)]
    total_audio = sum(len(x) for x in audios) / SR
    print(f"{len(rows)} utterances, {total_audio/60:.1f} min audio", flush=True)

    transcribe = load_backend(a.backend, a.model, a.threads)
    results = {"backend": a.backend, "model": a.model, "n": len(rows), "audio_min": total_audio / 60, "conditions": {}}
    for cond in a.conditions.split(","):
        crng = np.random.default_rng(a.seed + 1)
        refs, hyps, per = [], [], []
        t0 = time.time()
        for r, x in zip(rows, audios):
            xx = degrade(x, cond, crng, babble_pool)
            hyp = transcribe(xx)
            ref_n, hyp_n = normalize_text(r["transcription"]), normalize_text(hyp)
            refs.append(ref_n); hyps.append(hyp_n)
            per.append({"id": r["id"], "ref": ref_n, "hyp": hyp_n,
                        "wer": jiwer.wer(ref_n, hyp_n) if ref_n else None})
        el = time.time() - t0
        out = jiwer.process_words(refs, hyps)
        results["conditions"][cond] = {
            "wer": out.wer, "sub": out.substitutions, "del": out.deletions, "ins": out.insertions,
            "ref_words": sum(len(r.split()) for r in refs),
            "cer": jiwer.cer(refs, hyps), "rtf": el / total_audio, "utterances": per,
        }
        print(f"[{a.model}] {cond}: WER={out.wer*100:.2f}% CER={results['conditions'][cond]['cer']*100:.2f}% "
              f"RTF={el/total_audio:.2f}", flush=True)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(results, open(a.out, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
