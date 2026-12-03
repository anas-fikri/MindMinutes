"""Worker: menjalankan job pipeline dan retensi otomatis (Ps. 16, 42–44)."""
from __future__ import annotations

import logging
import os
import threading
import time
from datetime import timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import audit, jobs
from .config import get_settings
from .db import SessionLocal, VaultSession
from .models import Meeting, Recording, utcnow
from .pipeline.run import NotReady, Providers, process_manual_notes, process_recording
from .storage import audio_store
from .vault import Voiceprint

log = logging.getLogger("mindminutes.worker")


def _aware(dt):
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# Job yang sedang dikerjakan proses ini: thread denyut memperpanjang lease-nya.
_current: dict = {}
_current_lock = threading.Lock()


def run_one(providers: Providers | None = None) -> bool:
    """Jalankan satu job bila ada. True bila ada job yang diproses."""
    s = SessionLocal()
    vs = VaultSession()
    try:
        for dead in jobs.reap_exhausted(s):
            log.error("job %s gagal: %s", dead.id, jobs.ORPHANED)
            _mark_failed(s, dead.payload)
        s.commit()
        job = jobs.claim(s)
        if job is None:
            return False
        # Disalin sekarang: setelah rollback, atribut ORM dimuat ulang dan bisa berisi token worker lain.
        jid, token, attempts, kind, payload = job.id, job.claim_token, job.attempts, job.kind, dict(job.payload)
        with _current_lock:
            _current.update(id=jid, token=token)
        try:
            try:
                if kind == "process_recording":
                    summary = process_recording(s, vs, payload["recording_id"], providers)
                    log.info("recording %s: %s", payload["recording_id"], summary)
                elif kind == "process_manual_notes":
                    process_manual_notes(s, payload["meeting_id"])
                else:
                    raise ValueError(f"job tidak dikenal: {kind}")
                ok = jobs.complete(s, jid, token)
            except NotReady as e:
                s.rollback()
                ok = jobs.retry_later(s, jid, token, attempts, f"menunggu potongan: {e}", delay_s=10)
            except Exception as e:  # noqa: BLE001 — job harus tercatat gagal, bukan menjatuhkan worker
                log.exception("job %s gagal", jid)
                s.rollback()
                ok = jobs.retry_later(s, jid, token, attempts, repr(e))
                if ok and attempts >= jobs.MAX_ATTEMPTS:
                    _mark_failed(s, payload)
            if ok:
                s.commit()
            else:  # lease diambil worker lain (dianggap mati): hasil proses ini dibatalkan agar tidak menimpa
                s.rollback()
                log.warning("job %s: lease hilang, hasil dibatalkan (diproses worker lain)", jid)
        finally:
            with _current_lock:
                _current.clear()
        return True
    finally:
        s.close()
        vs.close()


def renew_current_lease() -> None:
    with _current_lock:
        jid, token = _current.get("id"), _current.get("token")
    if jid is None:
        return
    s = SessionLocal()
    try:
        if not jobs.renew(s, jid, token):
            log.warning("job %s: lease tidak bisa diperpanjang (sudah diambil worker lain)", jid)
    finally:
        s.close()


def _mark_failed(s: Session, payload: dict) -> None:
    rec = s.get(Recording, payload.get("recording_id", "")) if payload.get("recording_id") else None
    if rec:
        rec.status = "failed"
        m = s.get(Meeting, rec.meeting_id)
        if m:
            m.status = "failed"
        audit.record(s, "system:worker", "recording.failed", f"recording:{rec.id}")


def purge_expired(s: Session, vs: Session) -> dict:
    """Hapus audio melewati retensi & voiceprint tidak terpakai. Setiap pemusnahan tercatat di audit."""
    cfg = get_settings()
    now = utcnow()
    store = audio_store()
    purged_audio = 0
    for rec in s.scalars(select(Recording).where(Recording.finished_at.is_not(None), Recording.audio_purged_at.is_(None))):
        m = s.get(Meeting, rec.meeting_id)
        if m is None:
            continue
        due = _aware(rec.finished_at) + timedelta(days=m.retention_days_audio)
        if now >= due:
            files = store.delete_tree(rec.id)
            rec.audio_purged_at = now
            purged_audio += 1
            audit.record(s, "system:retention", "retention.audio_purged", f"recording:{rec.id}", files=files, retention_days=m.retention_days_audio)
    purged_vp = 0
    cutoff = now - timedelta(days=cfg.voiceprint_idle_days)
    for vp in list(vs.scalars(select(Voiceprint))):
        last = _aware(vp.last_used_at or vp.created_at)
        if last < cutoff:
            vs.delete(vp)
            purged_vp += 1
            audit.record(s, "system:retention", "retention.voiceprint_purged", f"person:{vp.person_id}", idle_days=cfg.voiceprint_idle_days)
    vs.commit()
    from .auth.sessions import purge_stale
    return {"audio": purged_audio, "voiceprints": purged_vp, **purge_stale(s)}


def heartbeat() -> None:
    """Tanda proses worker hidup (dibaca /metrics engine dan healthcheck container lewat volume data bersama)."""
    from .metrics import HEARTBEAT_FILE
    p = get_settings().data_dir / HEARTBEAT_FILE
    p.touch()
    os.utime(p)


def _heartbeat_forever(every_s: float = 15) -> None:  # pragma: no cover - thread jangka panjang
    # Thread terpisah: transkripsi panjang memblokir loop utama. Denyut + lease = proses hidup; job hidup tapi hang tertangkap
    # alert umur job running (updated_at tidak ikut diperpanjang).
    while True:
        try:
            heartbeat()
        except OSError as e:
            log.warning("denyut worker gagal: %s", e)
        try:
            renew_current_lease()
        except Exception as e:  # noqa: BLE001 — DB sesaat mati: coba lagi di denyut berikut (lease 120 dtk)
            log.warning("perpanjang lease gagal: %s", e)
        time.sleep(every_s)


def loop(poll_s: float = 2.0, purge_every_s: float = 3600) -> None:  # pragma: no cover - proses jangka panjang
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    threading.Thread(target=_heartbeat_forever, daemon=True, name="heartbeat").start()
    last_purge = 0.0
    providers = Providers.default()
    log.info("worker mulai (ASR=%s, embedder=%s, LLM=off)", providers.asr.name, providers.embedder.name if providers.embedder else "none")
    while True:
        if time.time() - last_purge > purge_every_s:
            s, vs = SessionLocal(), VaultSession()
            try:
                log.info("retensi: %s", purge_expired(s, vs))
                s.commit()
            finally:
                s.close(); vs.close()
            last_purge = time.time()
        if not run_one(providers):
            time.sleep(poll_s)
