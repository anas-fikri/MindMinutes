"""Policy persetujuan (D-003). Ini PENEGAK utama; UI hanya mencerminkan."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import ConsentRecord, Meeting, Participant

RECORDING = "recording"
VOICEPRINT = "voiceprint"


def subject_key(p: Participant) -> str:
    return f"person:{p.person_id}" if p.kind == "employee" and p.person_id else f"guest:{p.id}"


def _latest(s: Session, subject: str, purpose: str, scope: str) -> ConsentRecord | None:
    return s.scalars(
        select(ConsentRecord)
        .where(ConsentRecord.subject_key == subject, ConsentRecord.purpose == purpose, ConsentRecord.scope == scope)
        .order_by(ConsentRecord.decided_at.desc(), ConsentRecord.id.desc())
        .limit(1)
    ).first()


def state_of(s: Session, p: Participant, purpose: str, meeting_id: str) -> str:
    """granted | declined | pending. Persetujuan per rapat mengalahkan persetujuan standing."""
    subj = subject_key(p)
    rec = _latest(s, subj, purpose, f"meeting:{meeting_id}")
    if rec is None and p.kind == "employee":
        rec = _latest(s, subj, purpose, "standing")
    if rec is None or rec.withdrawn_at is not None:
        return "pending"
    return "granted" if rec.granted else "declined"


def person_consent(s: Session, person_id: str, purpose: str) -> bool:
    rec = _latest(s, f"person:{person_id}", purpose, "standing")
    return bool(rec and rec.granted and rec.withdrawn_at is None)


@dataclass
class Gate:
    ok: bool
    missing: list[str]


def recording_gate(s: Session, m: Meeting) -> Gate:
    present = [p for p in m.participants if p.present]
    missing = [p.id for p in present if state_of(s, p, RECORDING, m.id) != "granted"]
    return Gate(ok=bool(present) and not missing, missing=missing if present else [])


def grant(s: Session, p: Participant, meeting: Meeting, purpose: str, granted: bool, channel: str, evidence_ref: str | None) -> ConsentRecord:
    rec = ConsentRecord(subject_key=subject_key(p), purpose=purpose, scope=f"meeting:{meeting.id}", granted=granted,
                        notice_version=meeting.notice_version, channel=channel, evidence_ref=evidence_ref)
    s.add(rec)
    s.flush()
    return rec
