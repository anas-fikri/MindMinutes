"""Kalibrasi pemeriksa kualitas enrollment sidik suara (voiceprint_quality.assess) dengan suara manusia sungguhan.

Data: LibriVox-Indonesia (pembaca buku audio, ID pembaca = label). Tiap pembaca: dua rekaman ~30 dtk dari ucapan
berbeda (set1, set2). Varian buatan dari set1:
  clean · reverb (ruangan, RT60 ~0,5 dtk) · quiet (−40 dB) · clipped (×10) · noisy SNR 10/5 dB (derau putih)
  two_speakers (15 dtk A + 15 dtk B) · background_talker (B −12 dB di bawah A)
Plus: genuine = cos(set1, set2) pembaca sama; impostor = cos(set1 A, set1 B).

  python enrollment_quality.py --meta lv_train.csv.gz --audio-root x --onnx wespeaker_resnet34_LM.onnx --out results/enroll.json
"""
from __future__ import annotations

import argparse
import collections
import csv
import gzip
import json
import os
import sys
from itertools import combinations

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from mindminutes_engine.pipeline.audio import SR, decode_any  # noqa: E402
from mindminutes_engine.pipeline.providers import WeSpeakerEmbedder  # noqa: E402
from dataclasses import replace  # noqa: E402
from mindminutes_engine.voiceprint_quality import DEFAULT, assess, consistency  # noqa: E402
from mindminutes_engine.pipeline.audio import vad  # noqa: E402


def build(paths: list[str], root: str, seconds: float, gap: float = 0.4) -> tuple[np.ndarray, list[str]]:
    out, used, total = [], [], 0.0
    silence = np.zeros(int(gap * SR), np.float32)
    for p in paths:
        with open(os.path.join(root, p), "rb") as f:
            x = decode_any(f.read())
        out += [x, silence]
        used.append(p)
        total += len(x) / SR + gap
        if total >= seconds:
            break
    return np.concatenate(out)[: int(seconds * SR)], used


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-12)


def reverb(x: np.ndarray, rng: np.random.Generator, rt60: float = 0.5) -> np.ndarray:
    n = int(rt60 * SR)
    ir = rng.standard_normal(n) * np.exp(-6.9 * np.arange(n) / n)
    ir[0] = 1.0
    y = np.convolve(x, ir / np.abs(ir).sum() * 4)[: len(x)]
    return (y * (rms(x) / rms(y))).astype(np.float32)


def add_noise(x: np.ndarray, snr_db: float, rng: np.random.Generator) -> np.ndarray:
    speech = x[np.abs(x) > 0.01]
    n = rng.standard_normal(len(x)).astype(np.float32)
    return (x + n * rms(speech) / rms(n) / (10 ** (snr_db / 20))).astype(np.float32)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--meta", required=True)
    ap.add_argument("--audio-root", required=True)
    ap.add_argument("--onnx", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--exclude", default="2792", help="ID pembaca yang suaranya duplikat (lihat eksperimen speaker_id)")
    ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--floor-db", type=float, default=-60.0, help="derau dasar mikrofon (dBFS); jeda nol digital tidak realistis")
    ap.add_argument("--background-rel-db", type=float, default=None, help="uji ambang suara latar lain dari default")
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    th = replace(DEFAULT, background_rel_db=a.background_rel_db) if a.background_rel_db is not None else DEFAULT
    rows = [r for r in csv.DictReader(gzip.open(a.meta, "rt")) if r["language"] == "ind"]
    by = collections.defaultdict(list)
    for r in rows:
        if r["reader"] not in a.exclude.split(","):
            by[r["reader"]].append(r["path"])
    readers = sorted(k for k, v in by.items() if len(v) >= 30)
    emb = WeSpeakerEmbedder(a.onnx)
    sets: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for spk in readers:
        paths = list(by[spk]); rng.shuffle(paths)
        s1, used = build(paths, a.audio_root, a.seconds)
        s2, _ = build([p for p in paths if p not in used], a.audio_root, a.seconds)
        floor = lambda x: (x + rng.standard_normal(len(x)).astype(np.float32) * 10 ** (a.floor_db / 20)).astype(np.float32)  # noqa: E731
        sets[spk] = (floor(s1), floor(s2))
    print("pembaca:", readers, flush=True)

    variants: dict[str, list[np.ndarray]] = collections.defaultdict(list)
    ambients: dict[str, list[np.ndarray]] = collections.defaultdict(list)  # sampel hening 3 dtk sebelum membaca
    quiet_room = lambda: (rng.standard_normal(3 * SR).astype(np.float32) * 10 ** (a.floor_db / 20))  # noqa: E731
    for spk in readers:
        s1 = sets[spk][0]
        variants["clean"].append(s1)
        variants["noisy_snr20"].append(add_noise(s1, 20, rng))
        variants["reverb"].append(reverb(s1, rng))
        variants["quiet_-40dB"].append((s1 * 0.01).astype(np.float32))
        variants["clipped_x10"].append(np.clip(s1 * 10, -1, 1).astype(np.float32))
        variants["noisy_snr10"].append(add_noise(s1, 10, rng))
        variants["noisy_snr5"].append(add_noise(s1, 5, rng))
        for name in ("clean", "noisy_snr20", "reverb", "quiet_-40dB", "clipped_x10"):
            ambients[name].append(quiet_room())
        for snr in (10, 5):  # derau ruangan yang sama juga terdengar saat hening
            room_noise = add_noise(s1, snr, rng)[: 3 * SR] - s1[: 3 * SR]
            ambients[f"noisy_snr{snr}"].append((quiet_room() + room_noise).astype(np.float32))
    half = int(a.seconds / 2 * SR)
    for x, y in combinations(readers, 2):
        variants["two_speakers"].append(np.concatenate([sets[x][0][:half], sets[y][0][:half]]))
        ambients["two_speakers"].append(quiet_room())
        bg = sets[y][0][: len(sets[x][0])]
        for rel in (-12, -20):
            g = bg * rms(sets[x][0]) / rms(bg) * 10 ** (rel / 20)
            variants[f"background_talker_{rel}dB"].append((sets[x][0][: len(bg)] + g).astype(np.float32))
            ambients[f"background_talker_{rel}dB"].append((quiet_room() + g[-3 * SR:]).astype(np.float32))

    res: dict = {"readers": len(readers), "seconds": a.seconds, "thresholds": th.__dict__, "variants": {}}
    vecs: dict[str, np.ndarray] = {}
    for name, xs in variants.items():
        reasons, cons, snrs = collections.Counter(), [], []
        for i, x in enumerate(xs):
            q, v = assess(x, emb, ambient=ambients[name][i], prefer_silero=True, th=th)
            reasons[q.reason or "ok"] += 1
            snrs.append(q.snr_db)
            segs = vad(x, prefer_silero=True)
            speech = np.concatenate([x[int(s * SR):int(e * SR)] for s, e in segs]) if segs else x
            if len(speech) > 3 * 3 * SR:
                cons.append(consistency(speech, emb))
            if name == "clean" and v is not None:
                vecs[readers[i]] = v
        c = np.array(cons) if cons else np.array([np.nan])
        res["variants"][name] = {"n": len(xs), "outcome": dict(reasons),
                                 "consistency": {"min": float(np.nanmin(c)), "median": float(np.nanmedian(c)), "max": float(np.nanmax(c))},
                                 "snr_db": {"min": float(np.min(snrs)), "median": float(np.median(snrs)), "max": float(np.max(snrs))}}
        print(name, res["variants"][name], flush=True)

    from mindminutes_engine.pipeline.run import embed_for_enrollment
    genuine = [float(vecs[s] @ embed_for_enrollment(sets[s][1], emb)) for s in vecs]
    impostor = [float(vecs[x] @ vecs[y]) for x, y in combinations(sorted(vecs), 2)]
    res["genuine_set1_vs_set2"] = {"min": min(genuine), "median": float(np.median(genuine)), "max": max(genuine)}
    res["impostor_between_readers"] = {"min": min(impostor), "median": float(np.median(impostor)), "max": max(impostor)}
    print("genuine", res["genuine_set1_vs_set2"], "impostor", res["impostor_between_readers"], flush=True)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(res, open(a.out, "w"), indent=2)


if __name__ == "__main__":
    main()
