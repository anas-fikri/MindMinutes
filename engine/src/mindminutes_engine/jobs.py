"""Antrean job berbasis tabel dengan lease.

Klaim atomik lewat UPDATE ... WHERE (status, lease). Worker memperpanjang lease job yang sedang dikerjakan; worker yang
mati berhenti memperpanjang, sehingga job 'running'-nya diambil ulang setelah LEASE_S. Setiap klaim memberi token baru;
selesai/retry/perpanjang hanya berlaku untuk pemegang token terakhir, jadi worker yang kehilangan lease tidak menimpa.
"""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta

from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session

from .models import Job, utcnow

# Tanpa sinkronisasi ORM: evaluator Python membandingkan waktu naif (SQLite) dengan sadar zona dan gagal; pemanggil
# memuat ulang baris bila perlu.
_RAW = {"synchronize_session": False}

MAX_ATTEMPTS = 6
LEASE_S = 120  # diperpanjang tiap 15 dtk oleh thread denyut worker; 8x jeda sebelum dianggap mati
ORPHANED = "worker berhenti saat memproses (crash/restart/kehabisan memori); percobaan habis"


def enqueue(s: Session, kind: str, run_after: datetime | None = None, **payload) -> Job:
    job = Job(kind=kind, payload=payload, run_after=run_after or utcnow())
    s.add(job)
    s.flush()
    return job


def _orphaned(now: datetime):
    return and_(Job.status == "running", or_(Job.lease_until.is_(None), Job.lease_until < now))


def reap_exhausted(s: Session, now: datetime | None = None) -> list[Job]:
    """Job yatim yang percobaannya habis -> failed (job yang terus menjatuhkan worker tidak diulang tanpa batas)."""
    now = now or utcnow()
    out = []
    for job in s.scalars(select(Job).where(_orphaned(now), Job.attempts >= MAX_ATTEMPTS).order_by(Job.id)):
        res = s.execute(update(Job).where(Job.id == job.id, _orphaned(now))
                        .values(status="failed", last_error=ORPHANED, lease_until=None, claim_token=None), execution_options=_RAW)
        if res.rowcount == 1:
            out.append(job)
    return out


def claim(s: Session, now: datetime | None = None) -> Job | None:
    now = now or utcnow()
    ready = or_(and_(Job.status == "queued", Job.run_after <= now), and_(_orphaned(now), Job.attempts < MAX_ATTEMPTS))
    for job in s.scalars(select(Job).where(ready).order_by(Job.id).limit(5)):
        token = secrets.token_hex(16)
        res = s.execute(update(Job).where(Job.id == job.id, ready)
                        .values(status="running", attempts=Job.attempts + 1, updated_at=now,
                                lease_until=now + timedelta(seconds=LEASE_S), claim_token=token), execution_options=_RAW)
        if res.rowcount == 1:
            s.commit()
            s.refresh(job)
            return job
    return None


def _mine(job_id: int, token: str):
    return and_(Job.id == job_id, Job.claim_token == token, Job.status == "running")


def renew(s: Session, job_id: int, token: str, now: datetime | None = None) -> bool:
    """Perpanjang lease. updated_at dipertahankan (= waktu klaim) agar alert job macet tetap menangkap job yang hang."""
    now = now or utcnow()
    res = s.execute(update(Job).where(_mine(job_id, token))
                    .values(lease_until=now + timedelta(seconds=LEASE_S), updated_at=Job.updated_at), execution_options=_RAW)
    s.commit()
    return res.rowcount == 1


def complete(s: Session, job_id: int, token: str) -> bool:
    """False = lease sudah diambil worker lain: pemanggil wajib rollback hasilnya."""
    res = s.execute(update(Job).where(_mine(job_id, token))
                    .values(status="done", last_error=None, lease_until=None, claim_token=None), execution_options=_RAW)
    return res.rowcount == 1


def retry_later(s: Session, job_id: int, token: str, attempts: int, error: str, delay_s: float | None = None,
                count: bool = True) -> bool:
    """Gagal -> coba lagi dengan backoff; setelah MAX_ATTEMPTS -> failed (perlu tindakan admin). False = lease hilang.
    count=False: menunggu, bukan gagal (mis. potongan belum sampai); percobaan dikembalikan dan tidak pernah failed."""
    values: dict = {"last_error": error[:2000], "lease_until": None, "claim_token": None}
    if not count:
        values.update(status="queued", attempts=Job.attempts - 1, run_after=utcnow() + timedelta(seconds=delay_s or 30))
    elif attempts >= MAX_ATTEMPTS:
        values["status"] = "failed"
    else:
        values["status"] = "queued"
        values["run_after"] = utcnow() + timedelta(seconds=delay_s if delay_s is not None else min(600, 5 * 2 ** attempts))
    res = s.execute(update(Job).where(_mine(job_id, token)).values(**values), execution_options=_RAW)
    return res.rowcount == 1
