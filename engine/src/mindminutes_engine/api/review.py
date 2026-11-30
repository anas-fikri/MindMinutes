"""Endpoint baca hasil pipeline untuk aplikasi review.

TODO: autentikasi pengguna (OIDC/SSO) + ACL per rapat (hanya peserta & notulis). Sementara dilindungi token perangkat ruangan.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Candidate, Chunk, Meeting, Recording, Segment
from ..schemas import CandidateOutSchema, MeetingStatusOut, SegmentOut
from .deps import get_db, meeting_for_device

router = APIRouter(prefix="/v1")


@router.get("/meetings/{meeting_id}/status", response_model=MeetingStatusOut)
def meeting_status(m: Meeting = Depends(meeting_for_device), s: Session = Depends(get_db)):
    rec = s.scalars(select(Recording).where(Recording.meeting_id == m.id).order_by(Recording.started_at.desc())).first()
    n = s.scalar(select(func.count()).select_from(Chunk).where(Chunk.recording_id == rec.id)) if rec else 0
    return MeetingStatusOut(id=m.id, status=m.status, mode=m.mode, recording_status=rec.status if rec else None,
                            chunks_received=n or 0, total_chunks=rec.total_chunks if rec else None)


@router.get("/meetings/{meeting_id}/transcript", response_model=list[SegmentOut])
def transcript(m: Meeting = Depends(meeting_for_device), s: Session = Depends(get_db)):
    return list(s.scalars(select(Segment).where(Segment.meeting_id == m.id).order_by(Segment.start)))


@router.get("/meetings/{meeting_id}/candidates", response_model=list[CandidateOutSchema])
def candidates(m: Meeting = Depends(meeting_for_device), s: Session = Depends(get_db)):
    return list(s.scalars(select(Candidate).where(Candidate.meeting_id == m.id).order_by(Candidate.origin, Candidate.score.desc())))
