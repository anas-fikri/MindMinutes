"""Logika review & terbit (otoritatif di server). UI hanya mencerminkan (P2).

Prinsip: tidak ada yang terbit tanpa keputusan manusia. Kandidat dari aturan wajib dikonfirmasi/diabaikan,
PIC tugas wajib terkonfirmasi, dan keputusan/tugas tidak boleh bersumber dari "pembicara tidak dikenal".
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Candidate, Meeting, Minutes, Person, Recording, Segment, utcnow


@dataclass
class Check:
    id: str
    label: str
    ok: bool
    required: bool
    count: int = 0


def publish_checks(s: Session, m: Meeting) -> list[Check]:
    cands = list(s.scalars(select(Candidate).where(Candidate.meeting_id == m.id)))
    segs = {sg.id: sg for sg in s.scalars(select(Segment).where(Segment.meeting_id == m.id))}
    actions = [c for c in cands if c.kind == "action" and c.status != "dismissed"]
    bad_actions = [c for c in actions if c.status != "confirmed" or not (c.owner_person_id or c.owner_participant_id)]
    open_decisions = [c for c in cands if c.kind == "decision" and c.status == "suggested"]
    unknown_src = [c for c in cands if c.status == "confirmed"
                   and any(segs[i].identity_source == "unknown" for i in c.segment_ids if i in segs)]
    present = [p for p in m.participants if p.present]
    return [
        Check("actions_owned", f"Semua tugas punya PIC terkonfirmasi ({len(actions) - len(bad_actions)}/{len(actions)})", not bad_actions, True, len(bad_actions)),
        Check("decisions_decided", "Semua kandidat keputusan sudah dikonfirmasi atau diabaikan", not open_decisions, True, len(open_decisions)),
        Check("no_unknown_source", "Tidak ada keputusan/tugas yang disampaikan “Pembicara tidak dikenal”", not unknown_src, True, len(unknown_src)),
        Check("recipients", f"Penerima: {len(present)} peserta hadir", bool(present), True, len(present)),
    ]


def build_snapshot(s: Session, m: Meeting, publisher: Person) -> dict:
    cands = list(s.scalars(select(Candidate).where(Candidate.meeting_id == m.id, Candidate.status == "confirmed")))
    return {
        "meetingId": m.id, "title": m.title, "startsAt": m.starts_at.isoformat(), "roomName": m.room.name,
        "mode": m.mode, "aiUsage": m.ai_usage,
        "participants": [p.display_name for p in m.participants if p.present],
        "agenda": [ln.strip("-• ").strip() for ln in (m.agenda or "").splitlines() if ln.strip()],
        "decisions": [{"text": c.quote, "sourceSegmentIds": c.segment_ids} for c in cands if c.kind == "decision"],
        "actions": [{"text": c.quote, "owner": c.owner_name, "due": c.due_date.isoformat() if c.due_date else None,
                     "sourceSegmentIds": c.segment_ids} for c in cands if c.kind == "action"],
        "notes": m.review_notes,
        "publishedBy": publisher.display_name, "publishedAt": utcnow().isoformat(),
    }


def publish(s: Session, m: Meeting, publisher: Person) -> tuple[Minutes | None, list[Check]]:
    checks = publish_checks(s, m)
    if not all(c.ok for c in checks if c.required):
        return None, checks
    version = (s.scalar(select(Minutes.version).where(Minutes.meeting_id == m.id).order_by(Minutes.version.desc()).limit(1)) or 0) + 1
    mom = Minutes(meeting_id=m.id, version=version, snapshot=build_snapshot(s, m, publisher), published_by=publisher.id)
    s.add(mom)
    m.status = "published"
    s.flush()
    return mom, checks


def latest_minutes(s: Session, meeting_id: str) -> Minutes | None:
    return s.scalars(select(Minutes).where(Minutes.meeting_id == meeting_id).order_by(Minutes.version.desc()).limit(1)).first()


def audio_available(s: Session, m: Meeting) -> Recording | None:
    rec = s.scalars(select(Recording).where(Recording.meeting_id == m.id, Recording.status == "processed")
                    .order_by(Recording.started_at.desc())).first()
    return rec if rec and rec.audio_purged_at is None else None


def checks_json(checks: list[Check]) -> list[dict]:
    return [asdict(c) for c in checks]
