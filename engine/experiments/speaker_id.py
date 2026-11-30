"""Experiment B: voiceprint identification accuracy vs segment duration and mic condition.

Data: LibriVox-Indonesia (Indonesian audiobook readers, reader IDs as labels).
Protocol (meeting-like closed roster + strangers):
  * each reader: ~30 s clean enrollment (different book from test when available)
  * test windows of 1/2/4/8 s cut from held-out audio, under clean / farfield / farfield_hard
  * rosters: K readers enrolled, the rest act as non-enrolled strangers
  * one global threshold (EER point on clean 4 s trials) -> name / "unknown"
  * cluster mode: average embeddings of k windows of 2 s (identify per cluster, not per segment)

Usage:
  python speaker_id.py --meta metadata_train.csv.gz --audio-root x --onnx model.onnx --out results/spk.json
"""
from __future__ import annotations

import argparse, collections, csv, gzip, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from faster_whisper.audio import decode_audio
from common import SR, SpeakerEmbedder, degrade

DURS = [1.0, 2.0, 4.0, 8.0]
CONDS = ["clean", "farfield", "farfield_hard"]


def eer(target: np.ndarray, nontarget: np.ndarray) -> tuple[float, float]:
    scores = np.concatenate([target, nontarget])
    labels = np.concatenate([np.ones_like(target), np.zeros_like(nontarget)])
    order = np.argsort(scores)
    s, l = scores[order], labels[order]
    frr = np.cumsum(l) / l.sum()              # targets rejected if threshold above them
    far = 1 - np.cumsum(1 - l) / (1 - l).sum()
    i = np.argmin(np.abs(frr - far))
    return float((frr[i] + far[i]) / 2), float(s[i])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meta", required=True)
    ap.add_argument("--audio-root", required=True)
    ap.add_argument("--onnx", required=True)
    ap.add_argument("--enroll-s", type=float, default=30.0)
    ap.add_argument("--test-s", type=float, default=150.0)
    ap.add_argument("--windows", type=int, default=60)
    ap.add_argument("--roster", type=int, default=6)
    ap.add_argument("--trials", type=int, default=30)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--exclude", default="", help="comma-separated reader IDs to drop (e.g. duplicate voices)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    excluded = set(filter(None, a.exclude.split(",")))

    files = {}
    for root, _, fs in os.walk(a.audio_root):
        for f in fs:
            if f.endswith(".mp3"):
                files[f] = os.path.join(root, f)
    rows = [r for r in csv.DictReader(gzip.open(a.meta, "rt")) if r["language"] == "ind"]
    by_reader = collections.defaultdict(list)
    for r in rows:
        if os.path.basename(r["path"]) in files:
            by_reader[r["reader"]].append(r["path"])
    readers = sorted([k for k, v in by_reader.items() if len(v) >= 50 and k not in excluded])
    print("readers:", {k: len(by_reader[k]) for k in readers}, flush=True)

    emb = SpeakerEmbedder(a.onnx)
    enroll_audio, test_audio, cross_book = {}, {}, {}
    for spk in readers:
        paths = list(by_reader[spk]); rng.shuffle(paths)
        books = collections.Counter(p.split("/")[-2] for p in paths)
        enroll_book = books.most_common()[-1][0] if len(books) > 1 else None
        e_paths = [p for p in paths if enroll_book and p.split("/")[-2] == enroll_book] or paths
        t_paths = [p for p in paths if p not in set(e_paths)] if enroll_book else paths
        e, t, used = [], [], set()
        for p in e_paths:
            if sum(map(len, e)) >= a.enroll_s * SR: break
            e.append(decode_audio(files[os.path.basename(p)], sampling_rate=SR)); used.add(p)
        if sum(map(len, e)) < a.enroll_s * SR * 0.8:  # book too small -> fall back to same pool
            e_paths, t_paths, enroll_book = paths, paths, None
            e, used = [], set()
            for p in e_paths:
                if sum(map(len, e)) >= a.enroll_s * SR: break
                e.append(decode_audio(files[os.path.basename(p)], sampling_rate=SR)); used.add(p)
        for p in t_paths:
            if p in used: continue
            if sum(map(len, t)) >= a.test_s * SR: break
            t.append(decode_audio(files[os.path.basename(p)], sampling_rate=SR))
        enroll_audio[spk] = np.concatenate(e)[: int(a.enroll_s * SR)]
        test_audio[spk] = np.concatenate(t)
        cross_book[spk] = enroll_book is not None
        print(f"  {spk}: enroll {len(enroll_audio[spk])/SR:.0f}s, test {len(test_audio[spk])/SR:.0f}s, "
              f"cross-book={cross_book[spk]}", flush=True)

    E = {s: emb(enroll_audio[s]) for s in readers}
    W = {}  # (cond, dur) -> (embs [N,D], labels [N])
    t0 = time.time()
    for cond in CONDS:
        crng = np.random.default_rng(a.seed + 7)
        degraded = {s: degrade(test_audio[s], cond, crng,
                               [test_audio[o] for o in readers if o != s]) for s in readers}
        for d in DURS:
            n = int(d * SR); embs, labs = [], []
            for s in readers:
                x = degraded[s]
                for _ in range(a.windows):
                    off = crng.integers(0, len(x) - n)
                    embs.append(emb(x[off: off + n])); labs.append(s)
            W[(cond, d)] = (np.stack(embs), np.array(labs))
        print(f"  embedded {cond} ({time.time()-t0:.0f}s)", flush=True)

    # global threshold: EER point on clean 4 s verification trials
    def ver_scores(cond, d):
        X, y = W[(cond, d)]
        tgt, non = [], []
        for s in readers:
            sc = X @ E[s]
            tgt.append(sc[y == s]); non.append(sc[y != s])
        return np.concatenate(tgt), np.concatenate(non)

    _, tau = eer(*ver_scores("clean", 4.0))
    res = {"readers": len(readers), "excluded": sorted(excluded), "cross_book": cross_book, "roster": a.roster, "trials": a.trials,
           "threshold": tau, "eer": {}, "segment": {}, "cluster": {}}

    def identify(X, y, roster, strangers):
        R = np.stack([E[s] for s in roster]); names = np.array(roster)
        sc = X @ R.T; best = sc.argmax(1); top = sc.max(1); pred = names[best]
        enr = np.isin(y, roster); stg = np.isin(y, strangers)
        closed = float(np.mean(pred[enr] == y[enr]))
        named = top >= tau
        correct = float(np.mean(named[enr] & (pred[enr] == y[enr])))
        wrong = float(np.mean(named[enr] & (pred[enr] != y[enr])))
        unknown = float(np.mean(~named[enr]))
        stranger_named = float(np.mean(named[stg])) if stg.any() else float("nan")
        return closed, correct, wrong, unknown, stranger_named

    trial_rng = np.random.default_rng(a.seed + 99)
    rosters = []
    for _ in range(a.trials):
        perm = list(trial_rng.permutation(readers))
        rosters.append((perm[: a.roster], perm[a.roster:]))

    for cond in CONDS:
        for d in DURS:
            e_, _ = eer(*ver_scores(cond, d))
            res["eer"][f"{cond}|{d:g}s"] = e_
            X, y = W[(cond, d)]
            m = np.mean([identify(X, y, r, s) for r, s in rosters], axis=0)
            res["segment"][f"{cond}|{d:g}s"] = dict(zip(
                ["closed_set_acc", "correct_name", "wrong_name", "unknown", "stranger_named"], map(float, m)))
        # cluster mode: k windows of 2 s from the same speaker averaged
        X, y = W[(cond, 2.0)]
        for k in [1, 3, 10, 30]:
            agg, labs = [], []
            for s in readers:
                idx = np.where(y == s)[0]
                for _ in range(40):
                    pick = trial_rng.choice(idx, size=k, replace=False)
                    v = X[pick].mean(0); agg.append(v / np.linalg.norm(v)); labs.append(s)
            Xa, ya = np.stack(agg), np.array(labs)
            m = np.mean([identify(Xa, ya, r, s) for r, s in rosters], axis=0)
            res["cluster"][f"{cond}|k={k}x2s"] = dict(zip(
                ["closed_set_acc", "correct_name", "wrong_name", "unknown", "stranger_named"], map(float, m)))

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(res, open(a.out, "w"), indent=1)
    print(f"threshold={tau:.3f}")
    for key, v in res["segment"].items():
        print(f"SEG {key:22s} EER={res['eer'][key]*100:5.1f}%  closed={v['closed_set_acc']*100:5.1f}%  "
              f"named-correct={v['correct_name']*100:5.1f}%  wrong={v['wrong_name']*100:4.1f}%  "
              f"unknown={v['unknown']*100:4.1f}%  stranger-named={v['stranger_named']*100:4.1f}%")
    for key, v in res["cluster"].items():
        print(f"CLU {key:22s} closed={v['closed_set_acc']*100:5.1f}%  named-correct={v['correct_name']*100:5.1f}%  "
              f"wrong={v['wrong_name']*100:4.1f}%  unknown={v['unknown']*100:4.1f}%  stranger-named={v['stranger_named']*100:4.1f}%")


if __name__ == "__main__":
    main()
