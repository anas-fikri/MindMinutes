"""Policy persetujuan (D-003). Ini PENEGAK utama; UI hanya mencerminkan."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import ConsentRecord, Meeting, Participant

RECORDING = "recording"
VOICEPRINT = "voiceprint"
LOCAL_AI = "local_ai_summary"
STANDING_PURPOSES = (RECORDING, VOICEPRINT, LOCAL_AI)
CURRENT_NOTICE = "v1.2"  # versi pemberitahuan (Ps. 21) yang ditampilkan di aplikasi saat persetujuan standing diberikan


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


def standing_state(s: Session, person_id: str, purpose: str) -> str:
    """granted | not_granted (ditolak/ditarik) | none (belum pernah memutuskan)."""
    rec = _latest(s, f"person:{person_id}", purpose, "standing")
    if rec is None:
        return "none"
    return "granted" if rec.granted and rec.withdrawn_at is None else "not_granted"


def withdraw_standing(s: Session, person_id: str, purpose: str) -> ConsentRecord | None:
    """Tarik persetujuan standing (Ps. 9). Append-only: record lama diberi withdrawn_at, tidak dihapus.
    Rekaman: status kembali 'pending' → ditanya ulang per rapat saat check-in."""
    rec = _latest(s, f"person:{person_id}", purpose, "standing")
    if rec is None or not rec.granted or rec.withdrawn_at is not None:
        return None
    from .models import utcnow
    rec.withdrawn_at = utcnow()
    s.flush()
    return rec


def grant_standing(s: Session, person_id: str, purpose: str, channel: str = "app") -> ConsentRecord:
    rec = ConsentRecord(subject_key=f"person:{person_id}", purpose=purpose, scope="standing", granted=True,
                        notice_version=CURRENT_NOTICE, channel=channel)
    s.add(rec)
    s.flush()
    return rec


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
