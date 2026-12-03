"""API review untuk notulis (aplikasi web review). Pengguna masuk lewat SSO/OIDC (sesi cookie, api/auth.py).

ACL:
- draf (transkrip, kandidat, audio, edit, terbit): HANYA organizer/notulis rapat;
- MoM terbit & "Ini bukan saya": organizer + peserta (person) rapat itu.
"""
from __future__ import annotations

import io
from typing import Literal
import wave

import numpy as np
from fastapi import APIRouter, Body, Depends, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import audit
from ..models import Candidate, Chunk, Meeting, Person, Segment, utcnow
from ..pipeline.audio import SR, assemble
from ..review import all_minutes, audio_available, checks_json, correction_required, latest_minutes, minutes_version, publish, publish_checks
from ..schemas import (
    CandidateCreate, CandidatePatch, ClusterIdentityIn, MinutesOut, MinutesVersionOut, NotesIn, PublishCheckOut, PublishIn, ReviewCandidate,
    ReviewMeetingDetail, ReviewMeetingSummary, ReviewParticipant, SegmentOut, SegmentPatch,
)
from ..storage import audio_store
from .auth import actor as _actor
from .auth import current_user
from .deps import get_db

router = APIRouter(prefix="/v1/review")


def _meeting(s: Session, meeting_id: str) -> Meeting:
    m = s.get(Meeting, meeting_id)
    if m is None:
        raise HTTPException(404, "rapat tidak ditemukan")
    return m


def organizer_meeting(meeting_id: str, u: Person = Depends(current_user), s: Session = Depends(get_db)) -> Meeting:
    m = _meeting(s, meeting_id)
    if m.organizer_person_id != u.id:
        raise HTTPException(403, "hanya notulis rapat ini yang boleh membuka draf")
    return m


def _member(m: Meeting, u: Person) -> bool:
    return m.organizer_person_id == u.id or any(p.person_id == u.id for p in m.participants)


def _pending(s: Session, m: Meeting) -> int:
    return sum(c.count for c in publish_checks(s, m) if not c.ok and c.id != "recipients") if m.status == "ready_for_review" else 0


@router.get("/me")
def me(u: Person = Depends(current_user), s: Session = Depends(get_db)):
    from ..auth.roles import roles_of
    return {"personId": u.id, "displayName": u.display_name, "email": u.email, "roles": roles_of(s, u.id)}


@router.get("/meetings", response_model=list[ReviewMeetingSummary])
def my_meetings(u: Person = Depends(current_user), s: Session = Depends(get_db)):
    q = select(Meeting).where(Meeting.organizer_person_id == u.id, Meeting.status.in_(["processing", "ready_for_review", "published", "failed"])).order_by(Meeting.starts_at.desc())
    return [ReviewMeetingSummary(id=m.id, title=m.title, starts_at=m.starts_at, room_name=m.room.name, status=m.status, mode=m.mode,
                                 pending_items=_pending(s, m)) for m in s.scalars(q)]


@router.get("/meetings/{meeting_id}", response_model=ReviewMeetingDetail)
def meeting_detail(m: Meeting = Depends(organizer_meeting), s: Session = Depends(get_db)):
    return ReviewMeetingDetail(id=m.id, title=m.title, starts_at=m.starts_at, room_name=m.room.name, status=m.status, mode=m.mode,
                               sensitivity=m.sensitivity, ai_usage=m.ai_usage, retention_days_audio=m.retention_days_audio, agenda=m.agenda,
                               review_notes=m.review_notes, audio_available=audio_available(s, m) is not None,
                               participants=[ReviewParticipant(id=p.id, person_id=p.person_id, display_name=p.display_name, kind=p.kind)
                                             for p in m.participants if p.present],
                               published_version=(lambda mom: mom.version if mom else None)(latest_minutes(s, m.id)))


@router.get("/meetings/{meeting_id}/transcript", response_model=list[SegmentOut])
def transcript(m: Meeting = Depends(organizer_meeting), s: Session = Depends(get_db)):
    return list(s.scalars(select(Segment).where(Segment.meeting_id == m.id).order_by(Segment.start)))


@router.get("/meetings/{meeting_id}/candidates", response_model=list[ReviewCandidate])
def candidates(m: Meeting = Depends(organizer_meeting), s: Session = Depends(get_db)):
    return list(s.scalars(select(Candidate).where(Candidate.meeting_id == m.id).order_by(Candidate.kind, Candidate.id)))


def _editable(m: Meeting) -> None:
    if m.status != "ready_for_review":
        raise HTTPException(409, f"rapat berstatus {m.status}: tidak bisa diedit")


def _owner(m: Meeting, participant_id: str):
    p = next((x for x in m.participants if x.id == participant_id and x.present), None)
    if p is None:
        raise HTTPException(422, "PIC harus peserta yang hadir di rapat ini")
    return p


def _candidate(s: Session, cid: str, u: Person) -> tuple[Candidate, Meeting]:
    c = s.get(Candidate, cid)
    if c is None:
        raise HTTPException(404, "kandidat tidak ada")
    m = _meeting(s, c.meeting_id)
    if m.organizer_person_id != u.id:
        raise HTTPException(403, "hanya notulis")
    _editable(m)
    return c, m


@router.patch("/candidates/{candidate_id}", response_model=ReviewCandidate)
def patch_candidate(candidate_id: str, body: CandidatePatch, u: Person = Depends(current_user), s: Session = Depends(get_db)):
    c, m = _candidate(s, candidate_id, u)
    if body.quote is not None:
        c.quote = body.quote
    if body.clear_owner:
        c.owner_participant_id = c.owner_person_id = c.owner_name = None
        c.owner_source = None
    elif body.owner_participant_id:
        p = _owner(m, body.owner_participant_id)
        c.owner_participant_id, c.owner_person_id, c.owner_name, c.owner_source = p.id, p.person_id, p.display_name, "manual"
    if body.clear_due:
        c.due_date = None
    elif body.due_date:
        c.due_date = body.due_date
    if body.status:
        if body.status == "confirmed" and c.kind == "action" and not (c.owner_participant_id or c.owner_person_id):
            raise HTTPException(422, "tugas wajib punya PIC sebelum dikonfirmasi")
        c.status, c.decided_by, c.decided_at = body.status, u.id, utcnow()
    audit.record(s, _actor(u), "candidate.updated", f"candidate:{c.id}", meeting=m.id, status=c.status)
    s.flush()
    return c


@router.post("/meetings/{meeting_id}/candidates", response_model=ReviewCandidate, status_code=201)
def create_candidate(body: CandidateCreate, m: Meeting = Depends(organizer_meeting), u: Person = Depends(current_user), s: Session = Depends(get_db)):
    _editable(m)
    c = Candidate(meeting_id=m.id, kind=body.kind, quote=body.quote, origin="manual", score=0, matched_rules=["ditambahkan notulis"],
                  due_date=body.due_date, status="suggested")
    if body.owner_participant_id:
        p = _owner(m, body.owner_participant_id)
        c.owner_participant_id, c.owner_person_id, c.owner_name, c.owner_source = p.id, p.person_id, p.display_name, "manual"
    s.add(c)
    s.flush()
    audit.record(s, _actor(u), "candidate.created", f"candidate:{c.id}", meeting=m.id)
    return c


@router.post("/meetings/{meeting_id}/clusters/{cluster_id}/identity", response_model=list[SegmentOut])
def set_cluster_identity(cluster_id: str, body: ClusterIdentityIn, m: Meeting = Depends(organizer_meeting),
                         u: Person = Depends(current_user), s: Session = Depends(get_db)):
    """Beri/ganti nama SEKALI → berlaku untuk semua ucapan cluster. Tidak membuat/mengubah voiceprint (biometrik butuh consent & alur sendiri)."""
    _editable(m)
    segs = list(s.scalars(select(Segment).where(Segment.meeting_id == m.id, Segment.cluster_id == cluster_id)))
    if not segs:
        raise HTTPException(404, "cluster tidak ada")
    if body.participant_id:
        p = _owner(m, body.participant_id)
        pid, name, src = p.person_id, p.display_name, "manual"
    elif body.display_name and body.display_name.strip():
        pid, name, src = None, body.display_name.strip(), "manual"
    else:
        pid, name, src = None, segs[0].display_name if segs[0].identity_source == "unknown" else "Pembicara", "unknown"
    for sg in segs:
        sg.person_id, sg.display_name, sg.identity_source, sg.needs_review = pid, name, src, False if src == "manual" else sg.needs_review
        sg.confidence = None if src == "manual" else sg.confidence
    audit.record(s, _actor(u), "speaker.renamed", f"meeting:{m.id}", cluster=cluster_id, source=src, segments=len(segs))
    s.flush()
    return sorted(segs, key=lambda x: x.start)


@router.patch("/segments/{segment_id}", response_model=SegmentOut)
def patch_segment(segment_id: str, body: SegmentPatch, u: Person = Depends(current_user), s: Session = Depends(get_db)):
    sg = s.get(Segment, segment_id)
    if sg is None:
        raise HTTPException(404, "segmen tidak ada")
    m = _meeting(s, sg.meeting_id)
    if m.organizer_person_id != u.id:
        raise HTTPException(403, "hanya notulis")
    _editable(m)
    sg.corrections = [*(sg.corrections or []), {"from": sg.text, "to": body.text, "rule": "manual"}]
    sg.text, sg.edited_by = body.text, u.id
    audit.record(s, _actor(u), "segment.edited", f"segment:{sg.id}", meeting=m.id)
    s.flush()
    return sg


@router.put("/meetings/{meeting_id}/notes", status_code=204)
def put_notes(body: NotesIn, m: Meeting = Depends(organizer_meeting), s: Session = Depends(get_db)):
    _editable(m)
    m.review_notes = body.notes
    return Response(status_code=204)


@router.get("/meetings/{meeting_id}/publish-check", response_model=PublishCheckOut)
def publish_check(m: Meeting = Depends(organizer_meeting), s: Session = Depends(get_db)):
    checks = publish_checks(s, m)
    return PublishCheckOut(ok=all(c.ok for c in checks if c.required), checks=checks_json(checks))


@router.post("/meetings/{meeting_id}/publish", response_model=MinutesOut, responses={409: {"description": "checks_failed"}})
def do_publish(body: PublishIn | None = Body(default=None), m: Meeting = Depends(organizer_meeting), u: Person = Depends(current_user),
               s: Session = Depends(get_db)):
    s.refresh(m, with_for_update=True)  # PostgreSQL: serialkan terbit per rapat, status dibaca SETELAH kunci; SQLite: unique constraint
    _editable(m)
    note = body.correction_note if body else None
    if correction_required(s, m, note):
        return JSONResponse(status_code=422, content={"reason": "correction_note_required", "detail": "catatan koreksi wajib (min. 10 karakter)"})
    try:
        mom, checks = publish(s, m, u, note)
    except IntegrityError:
        # Versi yang sama baru saja diterbitkan permintaan lain. Seluruh transaksi request dibatalkan (belum ada tulisan lain
        # yang perlu dipertahankan); tanpa SAVEPOINT karena driver pysqlite bawaan tidak membukanya dengan benar.
        s.rollback()
        return JSONResponse(status_code=409, content={"reason": "concurrent_publish", "detail": "notulen baru saja diterbitkan; muat ulang"})
    if mom is None:
        return JSONResponse(status_code=409, content={"reason": "checks_failed", "checks": checks_json(checks)})
    audit.record(s, _actor(u), "minutes.published", f"minutes:{mom.id}", meeting=m.id, version=mom.version,
                 decisions=len(mom.snapshot["decisions"]), actions=len(mom.snapshot["actions"]),
                 **({"correction_note": mom.snapshot["correctionNote"]} if mom.version > 1 else {}))
    if m.sensitivity == "confidential":  # rapat rahasia: audio dihapus saat MoM terbit (UX-13)
        rec = audio_available(s, m)
        if rec:
            files = audio_store().delete_tree(rec.id)
            rec.audio_purged_at = utcnow()
            audit.record(s, "system:retention", "retention.audio_purged", f"recording:{rec.id}", reason="confidential_published", files=files)
    return MinutesOut(id=mom.id, version=mom.version, published_at=mom.published_at, snapshot=mom.snapshot)


@router.post("/meetings/{meeting_id}/reopen", response_model=ReviewMeetingDetail)
def reopen(m: Meeting = Depends(organizer_meeting), u: Person = Depends(current_user), s: Session = Depends(get_db)):
    """Buka lagi notulen terbit untuk koreksi. Peserta tetap melihat versi terbit terakhir sampai versi koreksi terbit."""
    mom = latest_minutes(s, m.id)
    if m.status != "published" or mom is None:
        return JSONResponse(status_code=409, content={"reason": "not_published", "detail": f"rapat berstatus {m.status}"})
    m.status = "ready_for_review"
    audit.record(s, _actor(u), "minutes.reopened", f"minutes:{mom.id}", meeting=m.id, version=mom.version)
    return meeting_detail(m, s)


@router.get("/meetings/{meeting_id}/minutes", response_model=MinutesOut)
def get_minutes(meeting_id: str, version: int | None = Query(default=None, ge=1), u: Person = Depends(current_user), s: Session = Depends(get_db)):
    m = _meeting(s, meeting_id)
    if not _member(m, u):
        raise HTTPException(403, "hanya peserta rapat")
    mom = minutes_version(s, m.id, version) if version else latest_minutes(s, m.id)
    if mom is None:
        raise HTTPException(404, "notulen belum terbit" if version is None else "versi tidak ada")
    return MinutesOut(id=mom.id, version=mom.version, published_at=mom.published_at, snapshot=mom.snapshot,
                      can_reopen=m.organizer_person_id == u.id and m.status == "published")


@router.get("/meetings/{meeting_id}/minutes/export")
def export_minutes(meeting_id: str, format: Literal["pdf", "docx"] = Query(...), version: int | None = Query(default=None, ge=1),
                   u: Person = Depends(current_user), s: Session = Depends(get_db)):
    """Unduh notulen terbit (snapshot, bukan draf) sebagai PDF atau DOCX. Dicatat di audit: dokumen memuat nama orang."""
    from .. import minutes_export
    from ..config import get_settings
    m = _meeting(s, meeting_id)
    if not _member(m, u):
        raise HTTPException(403, "hanya peserta rapat")
    mom = minutes_version(s, m.id, version) if version else latest_minutes(s, m.id)
    if mom is None:
        raise HTTPException(404, "notulen belum terbit" if version is None else "versi tidak ada")
    cfg = get_settings()
    if format == "pdf":
        body, media = minutes_export.to_pdf(mom.snapshot, mom.version, mom.published_at, cfg.timezone, cfg.pdf_font), "application/pdf"
    else:
        body, media = minutes_export.to_docx(mom.snapshot, mom.version, mom.published_at, cfg.timezone), minutes_export.DOCX_TYPE
    audit.record(s, _actor(u), "minutes.exported", f"minutes:{mom.id}", meeting=m.id, version=mom.version, format=format)
    return Response(body, media_type=media, headers={"Content-Disposition": minutes_export.content_disposition(mom.snapshot, mom.version, format),
                                                     "Cache-Control": "no-store"})


@router.get("/meetings/{meeting_id}/minutes/versions", response_model=list[MinutesVersionOut])
def minutes_versions(meeting_id: str, u: Person = Depends(current_user), s: Session = Depends(get_db)):
    m = _meeting(s, meeting_id)
    if not _member(m, u):
        raise HTTPException(403, "hanya peserta rapat")
    return [MinutesVersionOut(version=x.version, published_at=x.published_at, published_by=x.snapshot.get("publishedBy", ""),
                              correction_note=x.snapshot.get("correctionNote")) for x in all_minutes(s, m.id)]


@router.post("/segments/{segment_id}/not-me", status_code=204)
def not_me(segment_id: str, u: Person = Depends(current_user), s: Session = Depends(get_db)):
    """Peserta menyatakan ucapan ini bukan dirinya (hak koreksi, Ps. 6). Atribusi dicabut & ditandai untuk notulis."""
    sg = s.get(Segment, segment_id)
    if sg is None:
        raise HTTPException(404, "segmen tidak ada")
    if sg.person_id != u.id:
        raise HTTPException(403, "hanya orang yang namanya tercantum")
    sg.person_id, sg.display_name, sg.identity_source, sg.needs_review = None, "Tidak dikenal", "unknown", True
    sg.flags = [*(sg.flags or []), "not_me_reported"]
    audit.record(s, _actor(u), "segment.not_me", f"segment:{sg.id}", meeting=sg.meeting_id)
    return Response(status_code=204)


@router.get("/meetings/{meeting_id}/audio")
def audio_slice(start: float = Query(ge=0), end: float = Query(gt=0), m: Meeting = Depends(organizer_meeting),
                u: Person = Depends(current_user), s: Session = Depends(get_db)):
    """Putar dari sumber (U5). Maks 60 dtk per permintaan, hanya notulis, tidak untuk audio yang sudah dihapus.
    Setiap akses dicatat di audit (akuntabilitas pemrosesan data suara, UU PDP)."""
    if end - start > 60 or end <= start:
        raise HTTPException(422, "rentang 0–60 dtk")
    rec = audio_available(s, m)
    if rec is None:
        raise HTTPException(410, "audio tidak tersedia (dihapus sesuai retensi atau belum diproses)")
    store = audio_store()
    chunks = list(s.scalars(select(Chunk).where(Chunk.recording_id == rec.id).order_by(Chunk.seq)))
    x = assemble([store.read(c.path) for c in chunks])[int(start * SR): int(end * SR)]
    audit.record(s, _actor(u), "audio.played", f"recording:{rec.id}", meeting=m.id, start=round(start, 2), end=round(end, 2))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    return Response(buf.getvalue(), media_type="audio/wav", headers={"Cache-Control": "no-store"})
