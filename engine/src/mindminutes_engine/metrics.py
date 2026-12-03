"""Metrik Prometheus (format teks 0.0.4) tanpa dependensi tambahan.

Hanya untuk jaringan internal: Caddy tidak meneruskan /metrics, port engine tidak dibuka ke host.
Label hanya nilai tetap (metode, template rute, kode status, status job): tidak ada id, email, atau nama.
"""
from __future__ import annotations

import shutil
import threading
import time

from sqlalchemy import func, select

from .config import get_settings

BUCKETS = (0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
JOB_STATUSES = ("queued", "running", "done", "failed")
HEARTBEAT_FILE = "worker.heartbeat"
BACKUP_FILE = "backup.last"  # disentuh deploy/backup.sh setelah backup sukses

# Label dari klien dibatasi ke himpunan tetap: method acak (h11 menerima token apa pun) tidak boleh menambah series.
METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"})
UNMEASURED_PATHS = frozenset({"/healthz", "/metrics"})

_lock = threading.Lock()
_requests: dict[tuple[str, str, int], int] = {}
_buckets = [0] * (len(BUCKETS) + 1)
_sum = 0.0


def observe(method: str, route: str, status: int, seconds: float) -> None:
    global _sum
    method = method if method in METHODS else "other"
    with _lock:
        key = (method, route, status)
        _requests[key] = _requests.get(key, 0) + 1
        for i, le in enumerate(BUCKETS):
            if seconds <= le:
                _buckets[i] += 1
        _buckets[-1] += 1
        _sum += seconds


def _esc(v: str) -> str:
    return v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _age(ts, now) -> float:
    if ts is None:
        return 0.0
    if ts.tzinfo is None:  # SQLite mengembalikan waktu tanpa zona (disimpan UTC)
        ts = ts.replace(tzinfo=now.tzinfo)
    return max(0.0, (now - ts).total_seconds())


def render() -> str:
    from .db import SessionLocal
    from .models import DataRequest, Job, utcnow

    out: list[str] = []

    def metric(name: str, kind: str, help_: str, samples: list[tuple[str, float]]) -> None:
        out.append(f"# HELP {name} {help_}")
        out.append(f"# TYPE {name} {kind}")
        out.extend(f"{name}{labels} {value:g}" for labels, value in samples)

    up = 1
    jobs = {st: 0 for st in JOB_STATUSES}
    oldest_queued = oldest_running = 0.0
    dsr_open = dsr_overdue = 0
    rec_stale = 0
    now = utcnow()
    s = None
    try:
        s = SessionLocal()
        for st, n in s.execute(select(Job.status, func.count()).group_by(Job.status)):
            jobs[st] = n
        q = s.scalar(select(func.min(Job.run_after)).where(Job.status == "queued", Job.run_after <= now))
        r = s.scalar(select(func.min(Job.updated_at)).where(Job.status == "running"))
        oldest_queued, oldest_running = _age(q, now), _age(r, now)
        open_ = DataRequest.status.in_(("open", "in_progress"))
        dsr_open = s.scalar(select(func.count()).select_from(DataRequest).where(open_)) or 0
        dsr_overdue = s.scalar(select(func.count()).select_from(DataRequest).where(open_, DataRequest.due_at < now)) or 0
        from .recordings import stale_count
        rec_stale = stale_count(s, now)
    except Exception:  # DB mati: mm_up=0 tetap terkirim agar alert menyala, bukan scrape gagal diam-diam
        up = 0
    finally:
        if s is not None:
            s.close()

    cfg = get_settings()
    disk = shutil.disk_usage(cfg.data_dir)
    hb = cfg.data_dir / HEARTBEAT_FILE
    hb_age = time.time() - hb.stat().st_mtime if hb.exists() else -1
    bk = cfg.data_dir / BACKUP_FILE
    bk_age = time.time() - bk.stat().st_mtime if bk.exists() else -1

    metric("mm_up", "gauge", "1 bila engine bisa membaca database", [("", up)])
    if up:  # DB mati: jangan kirim nol palsu (delta() akan mengira ada kegagalan baru saat nilai kembali); alert = NoData
        metric("mm_jobs", "gauge", "Job pipeline per status", [(f'{{status="{st}"}}', n) for st, n in sorted(jobs.items())])
        metric("mm_job_oldest_queued_age_seconds", "gauge", "Umur job antre tertua yang sudah boleh jalan (0 = kosong)", [("", oldest_queued)])
        metric("mm_job_oldest_running_age_seconds", "gauge", "Lama job berjalan tertua (0 = tidak ada)", [("", oldest_running)])
        metric("mm_dsr_open", "gauge", "Permintaan hak subjek data yang belum selesai", [("", dsr_open)])
        metric("mm_dsr_overdue", "gauge", "Permintaan hak subjek data yang lewat tenggat", [("", dsr_overdue)])
        metric("mm_recordings_stale", "gauge", "Rekaman berstatus merekam tanpa potongan baru > 3 jam (sinyal selesai hilang)", [("", rec_stale)])
    metric("mm_data_disk_free_bytes", "gauge", "Ruang kosong volume data (audio)", [("", disk.free)])
    metric("mm_data_disk_total_bytes", "gauge", "Ukuran volume data", [("", disk.total)])
    metric("mm_worker_heartbeat_age_seconds", "gauge", "Detik sejak denyut worker terakhir (-1 = belum pernah)", [("", round(hb_age, 1))])
    metric("mm_backup_last_age_seconds", "gauge", "Detik sejak backup sukses terakhir (-1 = belum pernah)", [("", round(bk_age, 1))])
    with _lock:
        reqs = sorted(_requests.items())
        buckets, total_sum = list(_buckets), _sum
    metric("mm_http_requests_total", "counter", "Permintaan HTTP per rute",
           [(f'{{method="{_esc(m)}",route="{_esc(rt)}",status="{st}"}}', n) for (m, rt, st), n in reqs])
    les = [f"{b:g}" for b in BUCKETS] + ["+Inf"]
    metric("mm_http_request_duration_seconds", "histogram", "Durasi permintaan HTTP",
           [(f'_bucket{{le="{le}"}}', n) for le, n in zip(les, buckets)] + [("_sum", total_sum), ("_count", buckets[-1])])
    return "\n".join(out) + "\n"
