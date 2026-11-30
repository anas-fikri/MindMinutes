"""Antrean job berbasis tabel (klaim atomik via UPDATE ... WHERE status='queued')."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .models import Job, utcnow

MAX_ATTEMPTS = 6


def enqueue(s: Session, kind: str, run_after: datetime | None = None, **payload) -> Job:
    job = Job(kind=kind, payload=payload, run_after=run_after or utcnow())
    s.add(job)
    s.flush()
    return job


def claim(s: Session, now: datetime | None = None) -> Job | None:
    now = now or utcnow()
    for job in s.scalars(select(Job).where(Job.status == "queued", Job.run_after <= now).order_by(Job.id).limit(5)):
        res = s.execute(update(Job).where(Job.id == job.id, Job.status == "queued")
                        .values(status="running", attempts=Job.attempts + 1, updated_at=now))
        if res.rowcount == 1:
            s.commit()
            s.refresh(job)
            return job
    return None


def complete(s: Session, job: Job) -> None:
    job.status = "done"
    job.last_error = None


def retry_later(s: Session, job: Job, error: str, delay_s: float | None = None) -> None:
    """Gagal → coba lagi dengan backoff; setelah MAX_ATTEMPTS → failed (perlu tindakan admin)."""
    job.last_error = error[:2000]
    if job.attempts >= MAX_ATTEMPTS:
        job.status = "failed"
        return
    job.status = "queued"
    job.run_after = utcnow() + timedelta(seconds=delay_s if delay_s is not None else min(600, 5 * 2 ** job.attempts))
