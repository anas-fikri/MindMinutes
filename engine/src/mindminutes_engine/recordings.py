"""Menyelesaikan rekaman: satu jalur untuk perekam (API) dan admin (CLI), idempoten."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import audit, jobs
from .models import Chunk, Meeting, Recording, utcnow

STALE_AFTER = timedelta(hours=3)  # rekaman "merekam" tanpa potongan baru selama ini = sinyal selesai hilang (jeda wajar < 3 jam)


class FinishConflict(Exception):
    pass


def received_seqs(s: Session, recording_id: str) -> list[int]:
    return list(s.scalars(select(Chunk.seq).where(Chunk.recording_id == recording_id).order_by(Chunk.seq)))


def next_seq(s: Session, recording_id: str) -> int:
    top = s.scalar(select(func.max(Chunk.seq)).where(Chunk.recording_id == recording_id))
    return 0 if top is None else top + 1


def finish(s: Session, rec: Recording, total_chunks: int, actor: str) -> dict:
    """Ulangan dengan total yang sama = sukses tanpa job baru (perekam mengirim ulang saat respons hilang)."""
    if rec.status != "recording":
        if rec.status in ("finishing", "processed", "failed") and rec.total_chunks == total_chunks:
            return {"status": rec.status, "total": total_chunks}
        raise FinishConflict(f"rekaman berstatus {rec.status} (total {rec.total_chunks})")
    rec.status, rec.total_chunks, rec.finished_at = "finishing", total_chunks, utcnow()
    m = s.get(Meeting, rec.meeting_id)
    assert m is not None
    m.status = "processing"
    received = len(received_seqs(s, rec.id))
    jobs.enqueue(s, "process_recording", recording_id=rec.id)
    audit.record(s, actor, "recording.finished", f"recording:{rec.id}", total_chunks=total_chunks, received=received)
    return {"status": "queued", "received": received, "total": total_chunks}


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=utcnow().tzinfo)  # SQLite: waktu tanpa zona (disimpan UTC)


def stale_count(s: Session, now: datetime | None = None) -> int:
    now = now or utcnow()
    last_chunk = select(Chunk.recording_id, func.max(Chunk.received_at).label("last")).group_by(Chunk.recording_id).subquery()
    rows = s.execute(select(Recording.started_at, last_chunk.c.last)
                     .outerjoin(last_chunk, last_chunk.c.recording_id == Recording.id)
                     .where(Recording.status == "recording"))
    return sum(1 for started, last in rows if now - _aware(last or started) > STALE_AFTER)
