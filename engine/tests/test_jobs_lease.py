"""Lease job: job 'running' milik worker yang mati diambil ulang otomatis, tanpa SQL manual (T-z603)."""
from datetime import timedelta

from sqlalchemy import select

from mindminutes_engine import jobs
from mindminutes_engine.db import SessionLocal, session_scope
from mindminutes_engine.models import AuditEvent, Job, Meeting, Recording, utcnow


def _job(**kw) -> int:
    with session_scope() as s:
        j = Job(kind=kw.pop("kind", "uji"), payload=kw.pop("payload", {}), **kw)
        s.add(j)
        s.flush()
        return j.id


def _get(jid: int) -> Job:
    with session_scope() as s:
        j = s.get(Job, jid)
        s.expunge(j)
        return j


def test_expired_and_legacy_running_jobs_are_reclaimed(env):
    now = utcnow()
    expired = _job(status="running", attempts=1, lease_until=now - timedelta(seconds=1), updated_at=now - timedelta(hours=1))
    legacy = _job(status="running", attempts=1)  # dari versi tanpa lease: lease_until NULL
    s = SessionLocal()
    try:
        a = jobs.claim(s, now=now)
        b = jobs.claim(s, now=now)
        assert {a.id, b.id} == {expired, legacy}
        assert a.attempts == 2 and a.claim_token and a.lease_until is not None
        assert jobs.claim(s, now=now) is None
    finally:
        s.close()


def test_live_lease_not_taken_and_renew_keeps_updated_at(env):
    jid = _job()
    now = utcnow()  # sesudah enqueue: run_after <= now
    s = SessionLocal()
    try:
        j = jobs.claim(s, now=now)
        token, claimed_at = j.claim_token, _get(jid).updated_at
        assert jobs.claim(s, now=now + timedelta(seconds=jobs.LEASE_S - 1)) is None  # lease masih berlaku
        later = now + timedelta(seconds=jobs.LEASE_S - 1)
        assert jobs.renew(s, jid, token, now=later) is True
        assert jobs.claim(s, now=now + timedelta(seconds=jobs.LEASE_S + 5)) is None  # diperpanjang
        after = _get(jid)
        assert after.updated_at == claimed_at  # umur job running = sejak klaim: alert mm-job-stuck tetap jalan
        assert jobs.renew(s, jid, "token-lain", now=later) is False
    finally:
        s.close()


def test_worker_that_lost_lease_cannot_overwrite(env):
    jid = _job()
    now = utcnow()  # sesudah enqueue: run_after <= now
    s1, s2 = SessionLocal(), SessionLocal()
    try:
        old = jobs.claim(s1, now=now)
        old_token = old.claim_token
        new = jobs.claim(s2, now=now + timedelta(seconds=jobs.LEASE_S + 1))  # worker lama dianggap mati
        assert new is not None and new.id == jid and new.claim_token != old_token
        assert jobs.complete(s1, jid, old_token) is False
        assert jobs.retry_later(s1, jid, old_token, old.attempts, "x") is False
        s1.rollback()
        assert jobs.renew(s1, jid, old_token) is False
        assert jobs.complete(s2, jid, new.claim_token) is True
        s2.commit()
        assert _get(jid).status == "done"
    finally:
        s1.close(); s2.close()


def test_exhausted_crashing_job_fails_with_meeting(env):
    from mindminutes_engine import worker
    with session_scope() as s:
        m = s.scalars(select(Meeting)).first()
        rec = Recording(meeting_id=m.id, status="finishing")
        s.add(rec)
        s.flush()
        rid, mid = rec.id, m.id
    jid = _job(kind="process_recording", payload={"recording_id": rid}, status="running",
               attempts=jobs.MAX_ATTEMPTS, lease_until=utcnow() - timedelta(seconds=1))
    assert worker.run_one() is False  # tidak dijalankan lagi: langsung failed
    with session_scope() as s:
        j = s.get(Job, jid)
        assert j.status == "failed" and "worker berhenti" in j.last_error
        assert s.get(Recording, rid).status == "failed" and s.get(Meeting, mid).status == "failed"
        assert s.scalars(select(AuditEvent).where(AuditEvent.action == "recording.failed", AuditEvent.resource == f"recording:{rid}")).first()


def test_run_one_completes_reclaimed_job(env, monkeypatch):
    from mindminutes_engine import worker
    with session_scope() as s:
        mid = s.scalars(select(Meeting.id)).first()
    jid = _job(kind="process_manual_notes", payload={"meeting_id": mid}, status="running", attempts=1,
               lease_until=utcnow() - timedelta(seconds=1))
    called = []
    monkeypatch.setattr(worker, "process_manual_notes", lambda s, m: called.append(m))
    assert worker.run_one() is True
    assert called == [mid] and _get(jid).status == "done" and _get(jid).lease_until is None


def test_run_one_discards_result_when_lease_lost(env, monkeypatch, caplog):
    """Hasil worker yang kehilangan lease di tengah jalan dibatalkan (rollback), job tetap milik worker baru."""
    from mindminutes_engine import worker
    with session_scope() as s:
        m = s.scalars(select(Meeting)).first()
        mid, title = m.id, m.title
    jid = _job(kind="process_manual_notes", payload={"meeting_id": mid})

    def steal_then_write(s, m):
        with session_scope() as other:  # worker lain mengambil alih job ini
            other.get(Job, jid).claim_token = "milik-worker-lain"
        s.get(Meeting, m).title = "HASIL GANDA"
    monkeypatch.setattr(worker, "process_manual_notes", steal_then_write)
    with caplog.at_level("WARNING", logger="mindminutes.worker"):
        assert worker.run_one() is True
    assert "lease hilang" in caplog.text
    with session_scope() as s:
        assert s.get(Meeting, mid).title == title  # tulisan worker lama dibatalkan
        j = s.get(Job, jid)
        assert j.status == "running" and j.claim_token == "milik-worker-lain"


def test_run_one_renews_lease_while_job_runs(env, monkeypatch):
    """run_one sendiri memperpanjang lease (juga lewat run-once): job lebih lama dari lease tidak diklaim dua kali."""
    import time

    from mindminutes_engine import worker
    with session_scope() as s:
        mid = s.scalars(select(Meeting.id)).first()
    jid = _job(kind="process_manual_notes", payload={"meeting_id": mid})
    monkeypatch.setattr(jobs, "LEASE_S", 1)
    monkeypatch.setattr(worker, "RENEW_EVERY_S", 0.2)
    stolen = []

    def slow(s, m):
        time.sleep(2.5)  # > LEASE_S: tanpa perpanjangan, worker lain akan mengambil job ini
        other = SessionLocal()
        try:
            stolen.append(jobs.claim(other))
        finally:
            other.close()
    monkeypatch.setattr(worker, "process_manual_notes", slow)
    assert worker.run_one() is True
    assert stolen == [None] and _get(jid).status == "done"


def test_exhausted_manual_notes_job_fails_meeting(env):
    from mindminutes_engine import worker
    with session_scope() as s:
        mid = s.scalars(select(Meeting.id)).first()
    jid = _job(kind="process_manual_notes", payload={"meeting_id": mid}, status="running",
               attempts=jobs.MAX_ATTEMPTS, lease_until=utcnow() - timedelta(seconds=1))
    worker.run_one()
    with session_scope() as s:
        assert s.get(Job, jid).status == "failed" and s.get(Meeting, mid).status == "failed"
        assert s.scalars(select(AuditEvent).where(AuditEvent.action == "manual_notes.failed", AuditEvent.resource == f"meeting:{mid}")).first()


def test_renewer_stops_after_lease_lost(env, monkeypatch, caplog):
    import time

    from mindminutes_engine import worker
    jid = _job()
    s = SessionLocal()
    try:
        jobs.claim(s)
    finally:
        s.close()
    monkeypatch.setattr(worker, "RENEW_EVERY_S", 0.05)
    r = worker._LeaseRenewer(jid, "token-yang-sudah-hilang")
    with caplog.at_level("WARNING", logger="mindminutes.worker"):
        r.start()
        time.sleep(0.5)
        assert not r.is_alive()  # berhenti setelah gagal pertama, tidak mengulang tiap 15 dtk
        r.stop()
    assert caplog.text.count("lease tidak bisa diperpanjang") == 1
