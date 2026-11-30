from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from ..consent import RECORDING, VOICEPRINT, person_consent, state_of
from ..db import SessionLocal, VaultSession
from ..models import Device, Meeting, Person, Recording
from ..schemas import MeetingOut, ParticipantOut
from ..security import authenticate
from ..vault import Vault


def get_db() -> Iterator[Session]:
    s = SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def get_vault_db() -> Iterator[Session]:
    s = VaultSession()
    try:
        yield s
        s.commit()
    finally:
        s.close()


def current_device(authorization: str | None = Header(default=None), s: Session = Depends(get_db)) -> Device:
    token = authorization[7:] if authorization and authorization.lower().startswith("bearer ") else None
    dev = authenticate(s, token)
    if dev is None:
        raise HTTPException(401, "token perangkat tidak valid atau dicabut")
    return dev


def meeting_for_device(meeting_id: str, dev: Device = Depends(current_device), s: Session = Depends(get_db)) -> Meeting:
    m = s.get(Meeting, meeting_id)
    if m is None:
        raise HTTPException(404, "rapat tidak ditemukan")
    if m.room_id != dev.room_id:  # perangkat hanya boleh mengakses rapat di ruangannya
        raise HTTPException(403, "rapat bukan di ruangan perangkat ini")
    return m


def recording_for_device(recording_id: str, dev: Device = Depends(current_device), s: Session = Depends(get_db)) -> Recording:
    r = s.get(Recording, recording_id)
    if r is None:
        raise HTTPException(404, "rekaman tidak ditemukan")
    m = s.get(Meeting, r.meeting_id)
    if m is None or m.room_id != dev.room_id:
        raise HTTPException(403, "rekaman bukan di ruangan perangkat ini")
    return r


def participants_out(s: Session, vs: Session, m: Meeting) -> list[ParticipantOut]:
    vault = Vault(vs)
    out = []
    for p in m.participants:
        person = s.get(Person, p.person_id) if p.person_id else None
        vp = bool(p.kind == "employee" and person and person_consent(s, person.id, VOICEPRINT) and not person.voiceprint_paused_at
                  and vault.has(person.id))
        out.append(ParticipantOut(id=p.id, display_name=p.display_name, kind=p.kind, present=p.present,
                                  recording_consent=state_of(s, p, RECORDING, m.id), voiceprint_active=vp))
    return out


def meeting_out(s: Session, vs: Session, m: Meeting) -> MeetingOut:
    return MeetingOut(id=m.id, title=m.title, room_name=m.room.name, starts_at=m.starts_at, sensitivity=m.sensitivity,
                      retention_days_audio=m.retention_days_audio, ai_usage=m.ai_usage, notice_version=m.notice_version,
                      participants=participants_out(s, vs, m))
