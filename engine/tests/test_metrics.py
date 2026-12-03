"""/metrics untuk Prometheus: kesehatan operasional pilot tanpa data pribadi di label."""
import re
from datetime import timedelta

from fastapi.testclient import TestClient

from mindminutes_engine.db import session_scope
from mindminutes_engine.models import DataRequest, Job, Person, utcnow


def _metrics(env) -> str:
    from mindminutes_engine.api import create_app
    r = TestClient(create_app()).get("/metrics")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain; version=0.0.4")
    return r.text


def _val(text: str, name: str) -> float:
    m = re.search(rf"^{re.escape(name)} (\S+)$", text, re.M)
    assert m, f"{name} tidak ada"
    return float(m.group(1))


def test_metrics_queue_dsr_disk(env):
    old = utcnow() - timedelta(minutes=10)
    with session_scope() as s:
        s.add(Person(id="u-x", display_name="Rahasia Orang", email="rahasia@contoh.id"))
        s.add_all([Job(kind="process_recording", payload={}, status="queued", run_after=old),
                   Job(kind="process_recording", payload={}, status="failed", run_after=old)])
        s.flush()
        s.add_all([DataRequest(person_id="u-x", kind="erasure", due_at=utcnow() - timedelta(hours=1)),
                   DataRequest(person_id="u-x", kind="correction", due_at=utcnow() + timedelta(days=2)),
                   DataRequest(person_id="u-x", kind="other", status="done", due_at=old)])
    t = _metrics(env)
    assert _val(t, "mm_up") == 1
    assert _val(t, 'mm_jobs{status="queued"}') == 1 and _val(t, 'mm_jobs{status="failed"}') == 1
    assert _val(t, 'mm_jobs{status="running"}') == 0  # status tetap ada walau nol: alert tidak "hilang"
    assert 590 < _val(t, "mm_job_oldest_queued_age_seconds") < 700
    assert _val(t, "mm_dsr_open") == 2 and _val(t, "mm_dsr_overdue") == 1
    assert _val(t, "mm_data_disk_free_bytes") > 0 and _val(t, "mm_data_disk_total_bytes") >= _val(t, "mm_data_disk_free_bytes")
    assert "rahasia" not in t.lower() and "u-x" not in t  # tanpa data pribadi


def test_worker_heartbeat_age(env):
    from mindminutes_engine import worker
    assert _val(_metrics(env), "mm_worker_heartbeat_age_seconds") == -1  # belum pernah berdenyut
    worker.heartbeat()
    assert 0 <= _val(_metrics(env), "mm_worker_heartbeat_age_seconds") < 5


def test_backup_age(env):
    t = _metrics(env)
    assert _val(t, "mm_backup_last_age_seconds") == -1  # belum pernah backup: alert menyala
    (env["data"] / "backup.last").touch()
    assert 0 <= _val(_metrics(env), "mm_backup_last_age_seconds") < 5


def test_db_down_reports_up_zero(env, monkeypatch):
    """DB mati: scrape tetap berhasil dengan mm_up=0, agar alert menyala (bukan target hilang diam-diam)."""
    from mindminutes_engine import db

    def boom():
        raise RuntimeError("db mati")
    monkeypatch.setattr(db, "SessionLocal", boom)
    t = _metrics(env)
    assert _val(t, "mm_up") == 0
    # Gauge dari DB tidak dikirim (bukan 0 palsu): nol palsu lalu kembali N membuat delta() mengira ada job gagal baru
    for name in ("mm_jobs", "mm_job_oldest_queued_age_seconds", "mm_job_oldest_running_age_seconds", "mm_dsr_open", "mm_dsr_overdue", "mm_recordings_stale"):
        assert not re.search(rf"^{name}[{{ ]", t, re.M), name
    assert _val(t, "mm_data_disk_free_bytes") > 0  # metrik non-DB tetap ada


def test_http_counter_uses_route_template(client):
    client.get("/v1/review/meetings/m-tidak-ada-123")
    t = client.get("/metrics").text
    assert 'route="/v1/review/meetings/{meeting_id}"' in t
    assert "m-tidak-ada-123" not in t  # id tidak jadi label (kardinalitas & privasi)
    assert re.search(r'mm_http_request_duration_seconds_bucket\{le="\+Inf"\} [1-9]', t)


def _counts(text: str) -> dict:
    return {m.group(1): float(m.group(2)) for m in re.finditer(r"^mm_http_requests_total(\{.*\}) (\S+)$", text, re.M)}


def test_unhandled_exception_counted_as_500(env):
    """Crash di handler harus tercatat 500, kalau tidak alert 5xx diam saat API mati total."""
    from mindminutes_engine.api import create_app
    app = create_app()

    @app.get("/v1/uji-crash")
    def crash():
        raise RuntimeError("bug")
    c = TestClient(app, raise_server_exceptions=False)
    assert c.get("/v1/uji-crash").status_code == 500
    assert any('route="/v1/uji-crash",status="500"' in k for k in _counts(c.get("/metrics").text))


def test_method_label_bounded_and_probes_excluded(client):
    for i in range(5):
        client.request(f"ACAK{i}", "/v1/review/meetings/x")
    client.get("/healthz"); client.get("/metrics")
    keys = _counts(client.get("/metrics").text)
    assert not any("ACAK" in k for k in keys)  # method di luar daftar tetap -> "other", tidak menambah series
    assert any('method="other"' in k for k in keys)
    assert not any('route="/healthz"' in k or 'route="/metrics"' in k for k in keys)  # probe internal tidak mengencerkan rasio 5xx
