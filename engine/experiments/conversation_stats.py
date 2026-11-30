"""Experiment C: real Indonesian conversations (DataHive sample, CC BY 4.0).

Each participant is on its own stereo channel -> ground-truth "who spoke when" via per-channel VAD.
Measures:
  1. turn statistics: how much speech comes in short (<1 s, <2 s) segments, overlap ratio
  2. attribution on a single-mic mono mix (L+R) using voiceprints enrolled from each
     participant's own clean channel (2-candidate upper bound, by segment duration and overlap)

Usage:
  python conversation_stats.py --audio-dir datahive --onnx model.onnx --out results/conv.json
"""
from __future__ import annotations

import argparse, glob, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from faster_whisper.audio import decode_audio
from faster_whisper.vad import VadOptions, get_speech_timestamps
from common import SR, SpeakerEmbedder

BUCKETS = [(0, 1), (1, 2), (2, 4), (4, 1e9)]
HOP = 160  # 10 ms


def vad(x):
    opts = VadOptions(min_silence_duration_ms=300, speech_pad_ms=50, min_speech_duration_ms=150)
    return [(s["start"], s["end"]) for s in get_speech_timestamps(x, opts)]


def mask(segs, n):
    m = np.zeros(n // HOP + 1, dtype=bool)
    for s, e in segs:
        m[s // HOP: e // HOP] = True
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio-dir", required=True)
    ap.add_argument("--onnx", required=True)
    ap.add_argument("--enroll-s", type=float, default=30.0)
    ap.add_argument("--max-seg-s", type=float, default=10.0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    emb = SpeakerEmbedder(a.onnx)

    pooled_durs, pooled = [], {"n": 0, "correct": 0}
    by_bucket = {f"{lo}-{hi:g}s": [0, 0] for lo, hi in BUCKETS}
    by_overlap = {"clean_turn": [0, 0], "overlapped_turn": [0, 0]}
    convs = []
    for path in sorted(glob.glob(os.path.join(a.audio_dir, "*.mp3"))):
        L, R = decode_audio(path, sampling_rate=SR, split_stereo=True)
        n = min(len(L), len(R)); L, R = L[:n], R[:n]
        segs = {"L": vad(L), "R": vad(R)}
        mL, mR = mask(segs["L"], n), mask(segs["R"], n)
        any_ = mL | mR; both = mL & mR
        overlap = float(both.sum() / max(any_.sum(), 1))
        durs = [(e - s) / SR for ch in "LR" for s, e in segs[ch]]
        pooled_durs += durs
        other = {"L": mR, "R": mL}
        chan = {"L": L, "R": R}
        mono = (L + R) / 2

        # enrollment: first non-overlapped speech of each participant from their own channel
        E, used = {}, {"L": set(), "R": set()}
        for ch in "LR":
            buf, tot = [], 0
            for i, (s, e) in enumerate(segs[ch]):
                if other[ch][s // HOP: e // HOP].mean() > 0.05:
                    continue
                buf.append(chan[ch][s:e]); tot += e - s; used[ch].add(i)
                if tot >= a.enroll_s * SR:
                    break
            E[ch] = emb(np.concatenate(buf)) if buf else None
        if E["L"] is None or E["R"] is None:
            continue

        c_n = c_ok = 0
        for ch in "LR":
            for i, (s, e) in enumerate(segs[ch]):
                if i in used[ch] or (e - s) < 0.3 * SR:
                    continue
                d = (e - s) / SR
                e2 = min(e, s + int(a.max_seg_s * SR))
                v = emb(mono[s:e2])
                pred = "L" if v @ E["L"] >= v @ E["R"] else "R"
                ok = pred == ch
                c_n += 1; c_ok += ok
                for lo, hi in BUCKETS:
                    if lo <= d < hi:
                        b = by_bucket[f"{lo}-{hi:g}s"]; b[0] += 1; b[1] += ok
                ov = other[ch][s // HOP: e // HOP].mean() > 0.3
                b = by_overlap["overlapped_turn" if ov else "clean_turn"]; b[0] += 1; b[1] += ok
        pooled["n"] += c_n; pooled["correct"] += c_ok
        convs.append({"file": os.path.basename(path), "minutes": n / SR / 60, "segments": len(durs),
                      "overlap_ratio": overlap, "attribution_acc_mono": c_ok / max(c_n, 1)})
        print(f"{os.path.basename(path)}: {n/SR/60:.1f} min, {len(durs)} segs, overlap={overlap*100:.1f}%, "
              f"mono-mix attribution={c_ok/max(c_n,1)*100:.1f}% ({c_n} segs)", flush=True)

    d = np.array(pooled_durs)
    res = {
        "conversations": convs,
        "segments_total": int(len(d)),
        "segment_duration_median_s": float(np.median(d)),
        "share_segments_lt_1s": float(np.mean(d < 1)),
        "share_segments_lt_2s": float(np.mean(d < 2)),
        "share_speech_time_in_segments_lt_2s": float(d[d < 2].sum() / d.sum()),
        "attribution_acc_mono_overall": pooled["correct"] / max(pooled["n"], 1),
        "attribution_by_duration": {k: {"n": v[0], "acc": v[1] / max(v[0], 1)} for k, v in by_bucket.items()},
        "attribution_by_overlap": {k: {"n": v[0], "acc": v[1] / max(v[0], 1)} for k, v in by_overlap.items()},
    }
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(res, open(a.out, "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "conversations"}, indent=1))


if __name__ == "__main__":
    main()
