"""Orkestrasi job: rekaman → segmen beridentitas → kandidat MoM (tanpa AI generatif)."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import audit
from ..config import get_settings
from ..consent import VOICEPRINT, person_consent
from ..models import Bookmark, Candidate, Chunk, GlossaryEntry, Meeting, Person, Recording, Segment
from ..rules import GlossaryTerm, RosterPerson, Turn as RTurn, correct_glossary, filter_hallucination, find_candidates, name_mentions
from ..storage import audio_store
from ..vault import Vault
from .audio import SR, assemble, vad
from .diarize import diarize
from .providers import ASRProvider, EmbeddingProvider, make_asr, make_embedder

log = logging.getLogger(__name__)
MIN_SUPPORT_FOR_ID = 3  # ≥3 jendela (~3 dtk) sebelum mencoba identifikasi cluster


class NotReady(Exception):
    """Potongan belum lengkap; job dijadwalkan ulang."""


@lru_cache(maxsize=1)
def _default_asr() -> ASRProvider:
    s = get_settings()
    return make_asr(s.asr, s.asr_model)


@lru_cache(maxsize=1)
def _default_embedder() -> EmbeddingProvider | None:
    s = get_settings()
    return make_embedder(s.wespeaker_onnx) if s.diarizer != "single" else None


@dataclass
class Providers:
    asr: ASRProvider
    embedder: EmbeddingProvider | None

    @classmethod
    def default(cls) -> "Providers":
        return cls(_default_asr(), _default_embedder())


def _glossary(s: Session) -> list[GlossaryTerm]:
    return [GlossaryTerm(g.canonical, list(g.variants or [])) for g in s.scalars(select(GlossaryEntry))]


def _paused(s: Session, person_id: str) -> bool:
    """Ps. 11: identifikasi suara yang dijeda pemiliknya tidak dipakai (voiceprint tetap ada)."""
    p = s.get(Person, person_id)
    return bool(p and p.voiceprint_paused_at)


def process_recording(s: Session, vs: Session, recording_id: str, providers: Providers | None = None) -> dict:
    p = providers or Providers.default()
    cfg = get_settings()
    rec = s.get(Recording, recording_id)
    if rec is None:
        raise ValueError(f"recording {recording_id} tidak ada")
    m = s.get(Meeting, rec.meeting_id)
    assert m is not None
    chunks = list(s.scalars(select(Chunk).where(Chunk.recording_id == rec.id).order_by(Chunk.seq)))
    if rec.total_chunks is None or len(chunks) < rec.total_chunks or [c.seq for c in chunks] != list(range(len(chunks))):
        raise NotReady(f"{len(chunks)}/{rec.total_chunks} potongan")
    if rec.audio_purged_at is not None:
        raise ValueError("audio sudah dihapus sesuai retensi")

    store = audio_store()
    x = assemble([store.read(c.path) for c in chunks])
    speech = vad(x, prefer_silero=cfg.vad != "energy")
    diar = diarize(x, speech, p.embedder, threshold=0.5)

    # --- identifikasi per cluster (closed roster + consent voiceprint + threshold + margin) ---
    present = [pp for pp in m.participants if pp.present]
    roster_people = {pp.person_id: pp for pp in present if pp.kind == "employee" and pp.person_id and person_consent(s, pp.person_id, VOICEPRINT)
                     and not _paused(s, pp.person_id)}
    vault = Vault(vs)
    identity: dict[str, tuple[str | None, str, str, float | None, bool]] = {}  # cluster -> (person_id, name, source, conf, review)
    unknown_n = 0
    for cl in sorted({t.cluster for t in diar.turns}, key=lambda c: int(c.split("_")[1])):
        cent = diar.centroids.get(cl)
        if cent is not None and diar.support.get(cl, 0) >= MIN_SUPPORT_FOR_ID and roster_people:
            mt = vault.match(cent, list(roster_people), cfg.identify_threshold, cfg.identify_margin)
            if mt.person_id:
                identity[cl] = (mt.person_id, roster_people[mt.person_id].display_name, "voiceprint", round(mt.score, 3), False)
                continue
            if mt.reason == "low_margin":  # suara mirip: jangan memberi nama, minta review
                unknown_n += 1
                identity[cl] = (None, f"Pembicara {unknown_n}", "unknown", round(mt.score, 3), True)
                continue
        unknown_n += 1
        identity[cl] = (None, f"Pembicara {unknown_n}", "unknown", None, False)
    # Sengaja di sini, bukan sesudah pagar token job: transaksi vault tidak boleh terbuka selama ASR (memblokir
    # penghapusan sidik suara oleh subjek). Bila hasil job dibatalkan, yang tersisa hanya last_used_at bernilai sama.
    vs.commit()

    # --- ASR per giliran + aturan teks ---
    context = " ".join(g.canonical for g in _glossary(s)) if cfg.asr_glossary_hint else ""
    terms = _glossary(s)
    s.execute(delete(Segment).where(Segment.meeting_id == m.id))
    s.execute(delete(Candidate).where(Candidate.meeting_id == m.id))
    segments: list[Segment] = []
    for t in diar.turns:
        audio = x[int(t.start * SR): int(t.end * SR)]
        text, sig = p.asr.transcribe(audio, context)
        fr = filter_hallucination(text, sig, t.end - t.start)
        if fr.drop:
            continue
        fixed, corr = correct_glossary(fr.text, terms)
        pid, name, src, conf, review = identity[t.cluster]
        flags = list(fr.flags) + (["glossary_fixed"] if corr else [])
        segments.append(Segment(meeting_id=m.id, start=round(t.start, 2), end=round(t.end, 2), text=fixed, cluster_id=t.cluster,
                                person_id=pid, display_name=name, identity_source=src, confidence=conf, overlap=False,
                                needs_review=review or bool(fr.flags), flags=flags, corrections=corr))

    # --- saran nama dari sebutan (bukti lemah, ≥2 kejadian konsisten, tidak menimpa voiceprint) ---
    roster_all = [RosterPerson(pp.person_id, pp.id, pp.display_name) for pp in present]
    rturns = [RTurn(f"{i}", sg.start, sg.end, sg.text, sg.person_id, sg.display_name if sg.person_id else None) for i, sg in enumerate(segments)]
    votes: dict[str, list[RosterPerson]] = {}
    for i, rp in name_mentions(rturns, roster_all).items():
        if segments[i].identity_source == "unknown":
            votes.setdefault(segments[i].cluster_id, []).append(rp)
    for cl, rps in votes.items():
        top = max(set(r.participant_id for r in rps), key=[r.participant_id for r in rps].count)
        if [r.participant_id for r in rps].count(top) >= 2:
            rp = next(r for r in rps if r.participant_id == top)
            for sg in segments:
                if sg.cluster_id == cl and sg.identity_source == "unknown":
                    sg.identity_source, sg.display_name, sg.person_id, sg.needs_review = "name_mention", rp.name, rp.person_id, True
    s.add_all(segments)
    s.flush()

    # --- kandidat keputusan/tugas ---
    marks = [(b.kind, b.at) for b in s.scalars(select(Bookmark).where(Bookmark.meeting_id == m.id))]
    rturns = [RTurn(sg.id, sg.start, sg.end, sg.text, sg.person_id, sg.display_name if sg.person_id else None) for sg in segments]
    cands = find_candidates(rturns, roster_all, m.starts_at.date(), marks)
    for c in cands:
        s.add(Candidate(meeting_id=m.id, kind=c.kind, quote=c.quote, segment_ids=c.segment_ids, owner_person_id=c.owner_person_id,
                        owner_name=c.owner_name, owner_source=c.owner_source, due_date=c.due_date, matched_rules=c.matched_rules,
                        score=c.score, origin=c.origin))
    rec.status = "processed"
    m.status = "ready_for_review"
    summary = {"duration_s": round(len(x) / SR, 1), "speech_segments": len(speech), "turns": len(diar.turns), "segments": len(segments),
               "clusters": len(identity), "identified": sum(1 for v in identity.values() if v[0]), "candidates": len(cands),
               "diarization": diar.method, "asr": p.asr.name}
    audit.record(s, "system:pipeline", "recording.processed", f"recording:{rec.id}", **summary)
    return summary


def process_manual_notes(s: Session, meeting_id: str) -> dict:
    """Catatan Manual: tanpa audio. Tanda + baris catatan → kandidat (aturan yang sama)."""
    m = s.get(Meeting, meeting_id)
    assert m is not None
    s.execute(delete(Candidate).where(Candidate.meeting_id == m.id))
    roster = [RosterPerson(pp.person_id, pp.id, pp.display_name) for pp in m.participants if pp.present]
    n = 0
    for b in s.scalars(select(Bookmark).where(Bookmark.meeting_id == m.id)):
        if b.kind in ("decision", "action") and b.note:
            s.add(Candidate(meeting_id=m.id, kind=b.kind, quote=b.note, origin="bookmark", score=3, matched_rules=[f"ditandai: {b.kind}"]))
            n += 1
    lines = [ln.strip("-• ").strip() for ln in m.manual_notes.splitlines() if ln.strip()]
    turns = [RTurn(f"note-{i}", 0, 0, ln, None, None) for i, ln in enumerate(lines)]
    for c in find_candidates(turns, roster, m.starts_at.date(), []):
        s.add(Candidate(meeting_id=m.id, kind=c.kind, quote=c.quote, origin="rule", score=c.score, matched_rules=c.matched_rules,
                        owner_person_id=c.owner_person_id, owner_name=c.owner_name, owner_source=c.owner_source, due_date=c.due_date))
        n += 1
    m.status = "ready_for_review"
    audit.record(s, "system:pipeline", "manual_notes.processed", f"meeting:{m.id}", candidates=n)
    return {"candidates": n}


def embed_for_enrollment(audio: np.ndarray, embedder: EmbeddingProvider) -> np.ndarray:
    """Voiceprint dari ~30 dtk audio bersih: rata-rata embedding jendela 3 dtk."""
    win = 3 * SR
    embs = [embedder.embed(audio[i:i + win]) for i in range(0, max(1, len(audio) - win + 1), win)] or [embedder.embed(audio)]
    v = np.mean(embs, axis=0)
    return v / np.linalg.norm(v)
