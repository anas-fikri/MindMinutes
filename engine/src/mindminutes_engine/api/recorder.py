"""Endpoint untuk perangkat ruang rapat (kontrak v1). Semua aturan kepatuhan DITEGAKKAN di sini (P2)."""
from __future__ import annotations

import json
import secrets
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import audit, jobs
from ..config import get_settings
from ..consent import RECORDING, grant, recording_gate
from ..models import Bookmark, Chunk, Device, GuestLink, Meeting, Participant, Recording, utcnow
from ..schemas import AttendanceIn, BookmarkIn, FinishIn, GuestIn, GuestLinkOut, ManualNotesIn, MeetingOut, ParticipantOut, StartRecordingOut
from ..storage import audio_store, evidence_store
from .deps import current_device, get_db, get_vault_db, meeting_for_device, meeting_out, participants_out, recording_for_device

router = APIRouter(prefix="/v1")
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # tanpa 0/O/1/I/L agar mudah dibaca


def _actor(dev: Device) -> str:
    return f"device:{dev.id}"


@router.get("/rooms/{room_id}/meetings", response_model=list[MeetingOut])
def list_room_meetings(room_id: str, day: str = "today", dev: Device = Depends(current_device),
                       s: Session = Depends(get_db), vs: Session = Depends(get_vault_db)):
    if room_id != dev.room_id:
        raise HTTPException(403, "perangkat bukan milik ruangan ini")
    tz = ZoneInfo(get_settings().timezone)
    d = datetime.now(tz).date() if day == "today" else datetime.fromisoformat(day).date()
    start = datetime(d.year, d.month, d.day, tzinfo=tz)
    q = select(Meeting).where(Meeting.room_id == room_id, Meeting.starts_at >= start, Meeting.starts_at < start + timedelta(days=1)).order_by(Meeting.starts_at)
    return [meeting_out(s, vs, m) for m in s.scalars(q)]


@router.get("/meetings/{meeting_id}", response_model=MeetingOut)
def get_meeting(m: Meeting = Depends(meeting_for_device), s: Session = Depends(get_db), vs: Session = Depends(get_vault_db)):
    return meeting_out(s, vs, m)


@router.get("/meetings/{meeting_id}/participants", response_model=list[ParticipantOut])
def get_participants(m: Meeting = Depends(meeting_for_device), s: Session = Depends(get_db), vs: Session = Depends(get_vault_db)):
    return participants_out(s, vs, m)


@router.put("/meetings/{meeting_id}/participants/{participant_id}/attendance", response_model=list[ParticipantOut])
def set_attendance(participant_id: str, body: AttendanceIn, m: Meeting = Depends(meeting_for_device), dev: Device = Depends(current_device),
                   s: Session = Depends(get_db), vs: Session = Depends(get_vault_db)):
    p = next((x for x in m.participants if x.id == participant_id), None)
    if p is None:
        raise HTTPException(404, "peserta tidak ada")
    p.present = body.present
    audit.record(s, _actor(dev), "participant.attendance", f"participant:{p.id}", meeting=m.id, present=body.present, during=m.status)
    s.flush()
    return participants_out(s, vs, m)


@router.post("/meetings/{meeting_id}/guests", response_model=list[ParticipantOut])
def add_guest(body: GuestIn, m: Meeting = Depends(meeting_for_device), dev: Device = Depends(current_device),
              s: Session = Depends(get_db), vs: Session = Depends(get_vault_db)):
    n = sum(1 for p in m.participants if p.kind == "guest") + 1
    name = body.display_name.strip() or f"Tamu {n}"
    p = Participant(meeting_id=m.id, display_name=name, kind="guest", present=True, sort_order=len(m.participants))
    m.participants.append(p)
    s.flush()
    # Tamu tidak pernah punya voiceprint. Bila rapat sedang direkam, client menjeda otomatis (machine.ts);
    # engine mencatat kejadian ini untuk audit/penegakan lanjutan (lihat README: TODO consent hold).
    audit.record(s, _actor(dev), "participant.guest_added", f"participant:{p.id}", meeting=m.id, during=m.status)
    return participants_out(s, vs, m)


@router.post("/meetings/{meeting_id}/participants/{participant_id}/consent-link", response_model=GuestLinkOut)
def create_consent_link(participant_id: str, m: Meeting = Depends(meeting_for_device), dev: Device = Depends(current_device), s: Session = Depends(get_db)):
    p = next((x for x in m.participants if x.id == participant_id), None)
    if p is None:
        raise HTTPException(404, "peserta tidak ada")
    cfg = get_settings()
    code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
    link = GuestLink(code=code, meeting_id=m.id, participant_id=p.id, expires_at=utcnow() + timedelta(minutes=cfg.guest_link_minutes))
    s.add(link)
    audit.record(s, _actor(dev), "consent.link_created", f"participant:{p.id}", meeting=m.id)
    return GuestLinkOut(url=f"{cfg.public_base_url}/s/{code}", short_code=code, expires_at=link.expires_at)


@router.post("/meetings/{meeting_id}/consents/verbal", response_model=list[ParticipantOut])
async def verbal_consent(clip: UploadFile = File(...), participantIds: str = Form(...), noticeVersion: str = Form(...),
                         m: Meeting = Depends(meeting_for_device), dev: Device = Depends(current_device),
                         s: Session = Depends(get_db), vs: Session = Depends(get_vault_db)):
    try:
        ids = [str(x) for x in json.loads(participantIds)]
    except (ValueError, TypeError):
        raise HTTPException(422, "participantIds harus JSON array")
    targets = [p for p in m.participants if p.id in ids]
    if not targets or len(targets) != len(set(ids)):
        raise HTTPException(422, "peserta tidak valid untuk rapat ini")
    if noticeVersion != m.notice_version:
        raise HTTPException(409, "versi pemberitahuan berbeda, muat ulang check-in")
    data = await clip.read()
    if not data or len(data) > 2 * 1024 * 1024:
        raise HTTPException(413, "klip persetujuan kosong atau terlalu besar")
    ref = f"{m.id}/{uuid.uuid4().hex}.bin"
    evidence_store().write(ref, data)  # bukti terenkripsi, TERPISAH dari rekaman rapat
    for p in targets:
        grant(s, p, m, RECORDING, True, "verbal_recorded", f"evidence:{ref}")
    audit.record(s, _actor(dev), "consent.verbal_recorded", f"meeting:{m.id}", participants=[p.id for p in targets], evidence=ref)
    return participants_out(s, vs, m)


@router.post("/meetings/{meeting_id}/recordings", status_code=201, response_model=StartRecordingOut,
             responses={409: {"description": "consent_missing"}})
def start_recording(m: Meeting = Depends(meeting_for_device), dev: Device = Depends(current_device), s: Session = Depends(get_db)):
    gate = recording_gate(s, m)
    if not gate.ok:
        audit.record(s, _actor(dev), "recording.rejected", f"meeting:{m.id}", missing=gate.missing)
        s.commit()
        return JSONResponse(status_code=409, content={"reason": "consent_missing", "participantIds": gate.missing})
    active = s.scalars(select(Recording).where(Recording.meeting_id == m.id, Recording.status == "recording")).first()
    if active:  # idempoten: client retry tidak membuat rekaman ganda
        return StartRecordingOut(recording_id=active.id)
    rec = Recording(meeting_id=m.id)
    s.add(rec)
    m.status, m.mode = "recording", "recorded"
    s.flush()
    present = [p.id for p in m.participants if p.present]
    audit.record(s, _actor(dev), "recording.started", f"recording:{rec.id}", meeting=m.id, consented_participants=present)
    return StartRecordingOut(recording_id=rec.id)


@router.put("/recordings/{recording_id}/chunks/{seq}", status_code=204)
async def upload_chunk(seq: int, request: Request, rec: Recording = Depends(recording_for_device), s: Session = Depends(get_db)):
    cfg = get_settings()
    if rec.status not in ("recording", "finishing"):
        raise HTTPException(409, f"rekaman berstatus {rec.status}")
    if not 0 <= seq <= 100_000:
        raise HTTPException(422, "seq di luar rentang")
    ctype = request.headers.get("content-type", "")
    if not (ctype.startswith("audio/") or ctype.startswith("application/octet-stream")):
        raise HTTPException(415, "hanya audio")
    if int(request.headers.get("content-length") or 0) > cfg.max_chunk_bytes:
        raise HTTPException(413, "potongan terlalu besar")
    data = await request.body()
    if not data or len(data) > cfg.max_chunk_bytes:
        raise HTTPException(413 if data else 422, "potongan kosong atau terlalu besar")
    if s.scalars(select(Chunk).where(Chunk.recording_id == rec.id, Chunk.seq == seq)).first():
        return Response(status_code=204)  # idempoten (retry dari antrean unggah)
    path = f"{rec.id}/{seq:06d}.bin"
    size, digest = audio_store().write(path, data)
    s.add(Chunk(recording_id=rec.id, seq=seq, path=path, size=size, sha256=digest, mime=ctype.split(";")[0]))
    return Response(status_code=204)


@router.post("/recordings/{recording_id}/finish", status_code=202)
def finish_recording(body: FinishIn, rec: Recording = Depends(recording_for_device), dev: Device = Depends(current_device), s: Session = Depends(get_db)):
    if rec.status not in ("recording", "finishing"):
        raise HTTPException(409, f"rekaman berstatus {rec.status}")
    rec.status, rec.total_chunks, rec.finished_at = "finishing", body.total_chunks, utcnow()
    m = s.get(Meeting, rec.meeting_id)
    assert m is not None
    m.status = "processing"
    received = s.scalar(select(func.count()).select_from(Chunk).where(Chunk.recording_id == rec.id)) or 0
    jobs.enqueue(s, "process_recording", recording_id=rec.id)
    audit.record(s, _actor(dev), "recording.finished", f"recording:{rec.id}", total_chunks=body.total_chunks, received=received)
    return {"status": "queued", "received": received, "total": body.total_chunks}


@router.post("/meetings/{meeting_id}/bookmarks", status_code=204)
def add_bookmark(body: BookmarkIn, m: Meeting = Depends(meeting_for_device), s: Session = Depends(get_db)):
    existing = s.get(Bookmark, body.id)
    if existing and existing.meeting_id != m.id:
        raise HTTPException(409, "id bookmark bentrok")
    if not existing:
        s.add(Bookmark(id=body.id, meeting_id=m.id, kind=body.kind, at=body.at, note=body.note))
    return Response(status_code=204)


@router.delete("/meetings/{meeting_id}/bookmarks/{bookmark_id}", status_code=204)
def remove_bookmark(bookmark_id: str, m: Meeting = Depends(meeting_for_device), s: Session = Depends(get_db)):
    b = s.get(Bookmark, bookmark_id)
    if b and b.meeting_id == m.id:
        s.delete(b)
    return Response(status_code=204)


@router.put("/meetings/{meeting_id}/manual-notes", status_code=202)
def save_manual_notes(body: ManualNotesIn, m: Meeting = Depends(meeting_for_device), dev: Device = Depends(current_device), s: Session = Depends(get_db)):
    m.mode, m.manual_notes, m.status = "manual_notes", body.notes, "processing"
    for b in body.bookmarks:
        if not s.get(Bookmark, b.id):
            s.add(Bookmark(id=b.id, meeting_id=m.id, kind=b.kind, at=b.at, note=b.note))
    jobs.enqueue(s, "process_manual_notes", meeting_id=m.id)
    audit.record(s, _actor(dev), "manual_notes.saved", f"meeting:{m.id}", bookmarks=len(body.bookmarks), chars=len(body.notes))
    return {"status": "queued"}
