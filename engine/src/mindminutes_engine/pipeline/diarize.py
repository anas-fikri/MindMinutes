"""Diarization dasar: embedding jendela 1.5 dtk + clustering online/merge (cosine).

Ini baseline sederhana agar pipeline berjalan tanpa model gated. Untuk produksi, ganti adapter dengan
pyannote community-1 (CC BY 4.0) atau Nemotron 3 Diarization (OpenMDW, GPU) — lihat engine/README.md.
Ucapan pendek (<1 dtk) TIDAK diberi embedding sendiri; identitasnya diwarisi dari tetangga (77% ucapan <2 dtk).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .audio import SR
from .providers import EmbeddingProvider

WIN_S, HOP_S, MIN_WIN_S = 1.5, 0.75, 1.0


@dataclass
class Turn:
    start: float
    end: float
    cluster: str


@dataclass
class DiarResult:
    turns: list[Turn]
    centroids: dict[str, np.ndarray] = field(default_factory=dict)
    support: dict[str, int] = field(default_factory=dict)  # jumlah jendela per cluster
    method: str = "single"


def _merge_turns(segs: list[tuple[float, float, str]], max_gap: float = 1.0, max_len: float = 30.0) -> list[Turn]:
    out: list[Turn] = []
    for s, e, c in sorted(segs):
        if out and out[-1].cluster == c and s - out[-1].end <= max_gap and e - out[-1].start <= max_len:
            out[-1].end = max(out[-1].end, e)
        else:
            out.append(Turn(s, e, c))
    return out


def single_speaker(vad_segs: list[tuple[float, float]]) -> DiarResult:
    return DiarResult(_merge_turns([(s, e, "spk_0") for s, e in vad_segs]), method="single")


def diarize(x: np.ndarray, vad_segs: list[tuple[float, float]], embedder: EmbeddingProvider | None, threshold: float = 0.5) -> DiarResult:
    if embedder is None or not vad_segs:
        return single_speaker(vad_segs)
    wins: list[tuple[int, float, float, np.ndarray]] = []  # (seg_idx, start, end, emb)
    for i, (s, e) in enumerate(vad_segs):
        if e - s < MIN_WIN_S:
            continue
        t = s
        while t + MIN_WIN_S <= e:
            we = min(t + WIN_S, e)
            wins.append((i, t, we, embedder.embed(x[int(t * SR): int(we * SR)])))
            t += HOP_S
    if not wins:
        return single_speaker(vad_segs)

    # 1) online assignment
    cents: list[np.ndarray] = []
    members: list[list[int]] = []
    for wi, (_, _, _, emb) in enumerate(wins):
        sims = [float(emb @ (c / np.linalg.norm(c))) for c in cents]
        j = int(np.argmax(sims)) if sims else -1
        if j >= 0 and sims[j] >= threshold:
            cents[j] = cents[j] + emb; members[j].append(wi)
        else:
            cents.append(emb.copy()); members.append([wi])
    # 2) merge cluster yang centroid-nya mirip
    merged = True
    while merged and len(cents) > 1:
        merged = False
        unit = [c / np.linalg.norm(c) for c in cents]
        best, pair = threshold, None
        for a in range(len(unit)):
            for b in range(a + 1, len(unit)):
                sim = float(unit[a] @ unit[b])
                if sim >= best:
                    best, pair = sim, (a, b)
        if pair:
            a, b = pair
            cents[a] = cents[a] + cents[b]; members[a] += members[b]
            del cents[b], members[b]
            merged = True
    # 3) buang cluster sangat kecil (<3 jendela) ke centroid terdekat
    unit = [c / np.linalg.norm(c) for c in cents]
    big = [k for k, m in enumerate(members) if len(m) >= 3] or list(range(len(members)))
    label_of_win = {}
    for k, m in enumerate(members):
        for wi in m:
            target = k if k in big else max(big, key=lambda b: float(wins[wi][3] @ unit[b]))
            label_of_win[wi] = target
    order = sorted(set(label_of_win.values()), key=lambda k: min(wins[w][1] for w, l in label_of_win.items() if l == k))
    name = {k: f"spk_{n}" for n, k in enumerate(order)}

    # 4) label per segmen VAD = mayoritas jendela; segmen pendek mewarisi tetangga terdekat
    seg_votes: dict[int, list[str]] = {}
    for wi, k in label_of_win.items():
        seg_votes.setdefault(wins[wi][0], []).append(name[k])
    labeled: list[tuple[float, float, str]] = []
    for i, (s, e) in enumerate(vad_segs):
        votes = seg_votes.get(i)
        if votes:
            labeled.append((s, e, max(set(votes), key=votes.count)))
    for i, (s, e) in enumerate(vad_segs):
        if i in seg_votes:
            continue
        nearest = min(labeled, key=lambda t: min(abs(t[0] - e), abs(s - t[1])), default=(0, 0, "spk_0"))
        labeled.append((s, e, nearest[2]))

    centroids, support = {}, {}
    for k in order:
        embs = [wins[w][3] for w, l in label_of_win.items() if l == k]
        c = np.mean(embs, axis=0)
        centroids[name[k]] = c / np.linalg.norm(c)
        support[name[k]] = len(embs)
    return DiarResult(_merge_turns(labeled), centroids, support, method="embedding-cluster")
