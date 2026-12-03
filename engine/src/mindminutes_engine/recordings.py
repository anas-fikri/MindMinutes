"""Menyelesaikan rekaman: satu jalur untuk perekam (API) dan admin (CLI), idempoten."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from . import audit, jobs
from .models import Chunk, Job, Meeting, Recording, utcnow

STALE_AFTER = timedelta(hours=3)  # rekaman "merekam" tanpa potongan baru selama ini = sinyal selesai hilang (jeda wajar < 3 jam)


class FinishConflict(Exception):
    pass


def received_seqs(s: Session, recording_id: str) -> list[int]:
    return list(s.scalars(select(Chunk.seq).where(Chunk.recording_id == recording_id).order_by(Chunk.seq)))


def next_seq(s: Session, recording_id: str) -> int:
    top = s.scalar(select(func.max(Chunk.seq)).where(Chunk.recording_id == recording_id))
    return 0 if top is None else top + 1


def _ensure_job(s: Session, recording_id: str) -> bool:
    """Antrekan process_recording bila belum ada job hidup untuk rekaman ini. True = job baru.
    Baris rekaman dikunci dulu: dua pemanggil bersamaan (dua tab, tablet + CLI) tidak sama-sama melihat 'tidak ada job'."""
    s.execute(select(Recording.id).where(Recording.id == recording_id).with_for_update())  # SQLite: diabaikan (penulis tunggal)
    live = s.scalars(select(Job).where(Job.kind == "process_recording", Job.status.in_(("queued", "running"))))
    if any(j.payload.get("recording_id") == recording_id for j in live):
        return False
    jobs.enqueue(s, "process_recording", recording_id=recording_id)
    return True


def finish(s: Session, rec: Recording, total_chunks: int, actor: str) -> dict:
    """Ulangan dengan total yang sama = sukses tanpa job ganda (perekam mengirim ulang saat respons hilang)."""
    # UPDATE bersyarat, bukan baca-lalu-tulis: dua permintaan finish bersamaan tidak mengantrekan dua job
    won = s.execute(update(Recording).where(Recording.id == rec.id, Recording.status == "recording")
                    .values(status="finishing", total_chunks=total_chunks, finished_at=utcnow()),
                    execution_options={"synchronize_session": False}).rowcount == 1
    s.refresh(rec)
    if not won:
        if rec.status in ("finishing", "processed", "failed") and rec.total_chunks == total_chunks:
            if rec.status == "finishing":
                _ensure_job(s, rec.id)  # job lama hilang/gagal: finish ulang memulihkannya
            return {"status": rec.status, "total": total_chunks}
        raise FinishConflict(f"rekaman berstatus {rec.status} (total {rec.total_chunks})")
    m = s.get(Meeting, rec.meeting_id)
    assert m is not None
    m.status = "processing"
    received = len(received_seqs(s, rec.id))
    _ensure_job(s, rec.id)
    audit.record(s, actor, "recording.finished", f"recording:{rec.id}", total_chunks=total_chunks, received=received)
    return {"status": "queued", "received": received, "total": total_chunks}


def finish_with_received(s: Session, rec: Recording, actor: str) -> int | None:
    """Jalur admin: selesaikan dengan potongan yang sudah diterima. None = urutan bolong/kosong (ditolak)."""
    seqs = received_seqs(s, rec.id)
    if not seqs or seqs != list(range(len(seqs))):
        return None
    if rec.status == "recording":
        finish(s, rec, len(seqs), actor)
    elif rec.status == "finishing":  # menunggu potongan yang tak akan datang: total diturunkan ke yang diterima
        prev = rec.total_chunks
        rec.total_chunks = len(seqs)
        _ensure_job(s, rec.id)
        if prev != len(seqs):
            audit.record(s, actor, "recording.finished", f"recording:{rec.id}", total_chunks=len(seqs), received=len(seqs),
                         previous_total=prev)
    return rec.total_chunks


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=utcnow().tzinfo)  # SQLite: waktu tanpa zona (disimpan UTC)


def stale_count(s: Session, now: datetime | None = None) -> int:
    """Rekaman macet: tidak ada potongan baru > 3 jam dan masih menunggu potongan
    (status recording, atau finishing dengan potongan belum lengkap/bolong)."""
    now = now or utcnow()
    agg = (select(Chunk.recording_id, func.max(Chunk.received_at).label("last"), func.count().label("n"),
                  func.max(Chunk.seq).label("top")).group_by(Chunk.recording_id).subquery())
    rows = s.execute(select(Recording.status, Recording.started_at, Recording.finished_at, Recording.total_chunks,
                            agg.c.last, agg.c.n, agg.c.top)
                     .outerjoin(agg, agg.c.recording_id == Recording.id)
                     .where(Recording.status.in_(("recording", "finishing"))))
    stale = 0
    for status, started, finished, total, last, n, top in rows:
        if status == "finishing" and n is not None and n >= (total or 0) and top == n - 1:
            continue  # lengkap: sedang/akan diproses (job lama tertangkap alert job)
        ref = max(_aware(x) for x in (started, finished, last) if x is not None)
        stale += now - ref > STALE_AFTER
    return stale
