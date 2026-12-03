"""Sinyal selesai rekaman tahan gangguan + rekaman macet terdeteksi (T-erkr)."""
import json
import re
from datetime import timedelta

from sqlalchemy import select, update

from mindminutes_engine.db import session_scope
from mindminutes_engine.models import AuditEvent, Chunk, Job, Meeting, Recording, utcnow

from .conftest import tone_wav


def _start(client) -> dict:
    client.post("/v1/meetings/m-ops/consents/verbal", files={"clip": ("c.webm", b"klip", "audio/webm")},
                data={"participantIds": json.dumps(["g-1"]), "noticeVersion": "v1.2"})
    r = client.post("/v1/meetings/m-ops/recordings")
    assert r.status_code == 201
    return r.json()


def _put(client, rid, seq):
    assert client.put(f"/v1/recordings/{rid}/chunks/{seq}", content=tone_wav([(0.5, 300)]),
                      headers={"Content-Type": "audio/wav"}).status_code == 204


def _jobs(rid) -> int:
    with session_scope() as s:
        return len([j for j in s.scalars(select(Job).where(Job.kind == "process_recording")) if j.payload.get("recording_id") == rid])


def test_finish_is_idempotent(client):
    rid = _start(client)["recordingId"]
    _put(client, rid, 0)
    assert client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 1}).status_code == 202
    again = client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 1})  # respons pertama hilang, perekam mengulang
    assert again.status_code == 202 and _jobs(rid) == 1
    assert client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 5}).status_code == 409  # total lain: bukan ulangan
    with session_scope() as s:
        s.execute(update(Recording).where(Recording.id == rid).values(status="processed"))
    assert client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 1}).status_code == 202  # sudah diproses: tetap sukses
    assert _jobs(rid) == 1


def test_resumed_recording_returns_next_seq(client):
    first = _start(client)
    assert first["nextSeq"] == 0
    rid = first["recordingId"]
    for i in range(3):
        _put(client, rid, i)
    again = _start(client)  # tablet di-reload, operator menekan Mulai lagi
    assert again == {"recordingId": rid, "nextSeq": 3}  # lanjut dari #3, bukan menimpa #0..#2


def _metric(client, name) -> float:
    m = re.search(rf"^{re.escape(name)} (\S+)$", client.get("/metrics").text, re.M)
    assert m, name
    return float(m.group(1))


def test_stale_recording_metric(client):
    rid = _start(client)["recordingId"]
    _put(client, rid, 0)
    assert _metric(client, "mm_recordings_stale") == 0
    old = utcnow() - timedelta(hours=4)
    with session_scope() as s:
        s.execute(update(Chunk).where(Chunk.recording_id == rid).values(received_at=old))
        s.execute(update(Recording).where(Recording.id == rid).values(started_at=old - timedelta(hours=1)))
    assert _metric(client, "mm_recordings_stale") == 1
    with session_scope() as s:  # tanpa potongan sama sekali: dihitung dari started_at
        s.execute(update(Recording).where(Recording.id == rid).values(status="finishing"))
        s.add(Recording(meeting_id="m-ops", status="recording", started_at=old))
    assert _metric(client, "mm_recordings_stale") == 1


def test_cli_finish_recording(client, capsys):
    from mindminutes_engine.cli import main as cli
    rid = _start(client)["recordingId"]
    for i in range(2):
        _put(client, rid, i)
    capsys.readouterr()
    assert cli(["finish-recording", "--recording", rid]) == 0
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1]) == {"recording": rid, "totalChunks": 2, "status": "finishing"}
    assert cli(["finish-recording", "--recording", rid]) == 0  # sudah selesai: idempoten
    assert _jobs(rid) == 1
    assert cli(["finish-recording", "--recording", "rec-tidak-ada"]) == 2
    with session_scope() as s:
        rec = s.get(Recording, rid)
        assert rec.status == "finishing" and rec.total_chunks == 2
        assert s.get(Meeting, rec.meeting_id).status == "processing"
        ev = s.scalars(select(AuditEvent).where(AuditEvent.action == "recording.finished", AuditEvent.resource == f"recording:{rid}")).all()
        assert [e.actor for e in ev] == ["admin:cli"]


def test_cli_finish_recording_refuses_gap(client, capsys):
    from mindminutes_engine.cli import main as cli
    rid = _start(client)["recordingId"]
    _put(client, rid, 0)
    _put(client, rid, 2)  # #1 tidak pernah sampai
    assert cli(["finish-recording", "--recording", rid]) == 3
    assert "bolong" in capsys.readouterr().err
    with session_scope() as s:
        assert s.get(Recording, rid).status == "recording"


def test_finishing_recording_with_lost_job_is_requeued_by_repeat_finish(client):
    rid = _start(client)["recordingId"]
    _put(client, rid, 0)
    assert client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 2}).status_code == 202
    with session_scope() as s:  # job lama gagal/hilang, rekaman tertinggal di finishing
        for j in s.scalars(select(Job).where(Job.kind == "process_recording")):
            j.status = "failed"
    assert client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 2}).status_code == 202
    with session_scope() as s:
        live = [j for j in s.scalars(select(Job).where(Job.status == "queued")) if j.payload.get("recording_id") == rid]
    assert len(live) == 1
    assert client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 2}).status_code == 202
    assert _jobs(rid) == 2  # job hidup sudah ada: tidak menambah lagi


def test_finish_on_stale_object_does_not_enqueue_twice(client):
    """Dua finish bersamaan: yang kalah melihat status recording di memori tapi UPDATE bersyaratnya tidak menang."""
    from mindminutes_engine.recordings import finish
    rid = _start(client)["recordingId"]
    _put(client, rid, 0)
    with session_scope() as s1, session_scope() as s2:
        a, b = s1.get(Recording, rid), s2.get(Recording, rid)
        assert a.status == b.status == "recording"
        finish(s1, a, 1, "uji")
        s1.commit()
        assert finish(s2, b, 1, "uji")["status"] == "finishing"
    assert _jobs(rid) == 1


def test_waiting_for_chunks_does_not_use_up_attempts(client):
    from mindminutes_engine import jobs, worker
    rid = _start(client)["recordingId"]
    _put(client, rid, 0)
    assert client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 2}).status_code == 202
    for _ in range(jobs.MAX_ATTEMPTS + 2):
        with session_scope() as s:
            s.execute(update(Job).values(run_after=utcnow() - timedelta(seconds=1)))
        worker.run_one()
    with session_scope() as s:
        j = next(j for j in s.scalars(select(Job)) if j.payload.get("recording_id") == rid)
        assert j.status == "queued" and j.attempts == 0 and "menunggu potongan" in j.last_error
        assert s.get(Recording, rid).status == "finishing"


def test_stale_metric_counts_finishing_recording_missing_chunks(client):
    rid = _start(client)["recordingId"]
    _put(client, rid, 0)
    assert client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 3}).status_code == 202
    old = utcnow() - timedelta(hours=4)
    with session_scope() as s:
        s.execute(update(Chunk).where(Chunk.recording_id == rid).values(received_at=old))
        s.execute(update(Recording).where(Recording.id == rid).values(started_at=old, finished_at=old))
    assert _metric(client, "mm_recordings_stale") == 1
    with session_scope() as s:  # lengkap: sedang diproses, bukan macet
        s.execute(update(Recording).where(Recording.id == rid).values(total_chunks=1))
    assert _metric(client, "mm_recordings_stale") == 0


def test_cli_finishes_finishing_recording_with_received_chunks(client, capsys):
    from mindminutes_engine.cli import main as cli
    rid = _start(client)["recordingId"]
    for i in range(2):
        _put(client, rid, i)
    assert client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 3}).status_code == 202  # #2 tak akan datang
    with session_scope() as s:
        for j in s.scalars(select(Job)):
            j.status = "failed"
    capsys.readouterr()
    assert cli(["finish-recording", "--recording", rid]) == 0
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1]) == {"recording": rid, "totalChunks": 2, "status": "finishing"}
    with session_scope() as s:
        live = [j for j in s.scalars(select(Job).where(Job.status == "queued")) if j.payload.get("recording_id") == rid]
        assert len(live) == 1
        ev = s.scalars(select(AuditEvent).where(AuditEvent.action == "recording.finished", AuditEvent.actor == "admin:cli")).one()
        assert ev.detail["previous_total"] == 3
    assert client.post(f"/v1/recordings/{rid}/finish", json={"totalChunks": 3}).status_code == 409  # tablet kembali: niat lama dibuang


def test_cli_finish_conflict_exits_3(client, capsys, monkeypatch):
    from mindminutes_engine import recordings
    from mindminutes_engine.cli import main as cli
    rid = _start(client)["recordingId"]
    _put(client, rid, 0)

    def raced(s, rec, actor):  # tablet menyelesaikan dengan total lain di antara baca dan UPDATE CLI
        raise recordings.FinishConflict("rekaman berstatus finishing (total 5)")
    monkeypatch.setattr(recordings, "finish_with_received", raced)
    assert cli(["finish-recording", "--recording", rid]) == 3
    assert "total 5" in capsys.readouterr().err
