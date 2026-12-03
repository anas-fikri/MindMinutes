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


RENEW_EVERY_S = 15.0  # lease 120 dtk: 8x kesempatan memperpanjang sebelum dianggap mati


class _LeaseRenewer(threading.Thread):
    """Memperpanjang lease satu job selama diproses. Thread sendiri (bukan denyut): DB lambat tidak membuat worker
    tampak mati, dan setiap pemanggil run_one (loop maupun run-once) terlindungi."""

    def __init__(self, job_id: int, token: str):
        super().__init__(daemon=True, name=f"lease-{job_id}")
        self.job_id, self.token = job_id, token
        self._halt = threading.Event()  # bukan _stop: Thread._stop() dipanggil join() di Python 3.12

    def run(self) -> None:
        while not self._halt.wait(RENEW_EVERY_S):
            s = SessionLocal()
            try:
                if not jobs.renew(s, self.job_id, self.token):
                    if not self._halt.is_set():  # sekali saja: token tidak akan kembali, mengulang hanya mengubur log
                        log.warning("job %s: lease tidak bisa diperpanjang (sudah diambil worker lain)", self.job_id)
                    return
            except Exception as e:  # noqa: BLE001 — DB sesaat mati: coba lagi berikutnya (lease 120 dtk)
                log.warning("job %s: perpanjang lease gagal: %s", self.job_id, e)
            finally:
                s.close()

    def stop(self) -> None:
        self._halt.set()
        self.join(timeout=10)  # perpanjangan yang tertahan DB tidak boleh menahan job; pagar token tetap berlaku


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
        renewer = _LeaseRenewer(jid, token)
        renewer.start()
        error: Exception | None = None
        try:
            if kind == "process_recording":
                summary = process_recording(s, vs, payload["recording_id"], providers)
                log.info("recording %s: %s", payload["recording_id"], summary)
            elif kind == "process_manual_notes":
                process_manual_notes(s, payload["meeting_id"])
            else:
                raise ValueError(f"job tidak dikenal: {kind}")
        except Exception as e:  # noqa: BLE001 — job harus tercatat gagal, bukan menjatuhkan worker
            error = e
        finally:
            renewer.stop()  # sebelum pagar: tidak ada perpanjangan yang balapan dengan complete/retry
        if error is None:
            ok = jobs.complete(s, jid, token)
        elif isinstance(error, NotReady):
            s.rollback()
            # potongan bisa tertahan di tablet berjam-jam: menunggu tidak menghabiskan percobaan (alert mm-recording-stale menangkapnya)
            ok = jobs.retry_later(s, jid, token, attempts, f"menunggu potongan: {error}", delay_s=30, count=False)
        else:
            log.error("job %s gagal", jid, exc_info=error)
            s.rollback()
            ok = jobs.retry_later(s, jid, token, attempts, repr(error))
            if ok and attempts >= jobs.MAX_ATTEMPTS:
                _mark_failed(s, payload)
        if ok:
            s.commit()
        else:  # lease diambil worker lain (dianggap mati): hasil proses ini dibatalkan agar tidak menimpa
            s.rollback()
            log.warning("job %s: lease hilang, hasil dibatalkan (diproses worker lain)", jid)
        return True
    finally:
        s.close()
        vs.close()


def _mark_failed(s: Session, payload: dict) -> None:
    rec = s.get(Recording, payload.get("recording_id", "")) if payload.get("recording_id") else None
    if rec:
        rec.status = "failed"
        m = s.get(Meeting, rec.meeting_id)
        if m:
            m.status = "failed"
        audit.record(s, "system:worker", "recording.failed", f"recording:{rec.id}")
        return
    m = s.get(Meeting, payload.get("meeting_id", "")) if payload.get("meeting_id") else None
    if m:  # catatan manual: rapat tidak boleh "diproses" selamanya
        m.status = "failed"
        audit.record(s, "system:worker", "manual_notes.failed", f"meeting:{m.id}")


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
    # Thread terpisah: transkripsi panjang memblokir loop utama. Tanpa DB: denyut = proses hidup. Lease job diperpanjang
    # _LeaseRenewer; job hidup tapi hang tertangkap alert umur job running (updated_at tidak ikut diperpanjang).
    while True:
        try:
            heartbeat()
        except OSError as e:
            log.warning("denyut worker gagal: %s", e)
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
