---
id: T-erkr
title: 'Perekam: sinyal selesai rekaman tahan gangguan (persist recordingId/totalChunks, kirim ulang) + deteksi rekaman macet d…'
status: done
profile: standard
created: "2026-12-03T07:15:05Z"
updated: "2026-12-03T10:43:38Z"
closed: "2026-12-03T10:43:38Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: ecca6eef23dc8fd678cc6d2a98f45eb9eaecb932
paths:
  - deploy/README.md
  - deploy/RUNBOOK.md
  - deploy/monitoring/grafana/provisioning/alerting/rules.yaml
  - engine/README.md
  - engine/src/mindminutes_engine/api/recorder.py
  - engine/src/mindminutes_engine/cli.py
  - engine/src/mindminutes_engine/jobs.py
  - engine/src/mindminutes_engine/metrics.py
  - engine/src/mindminutes_engine/recordings.py
  - engine/src/mindminutes_engine/schemas.py
  - engine/src/mindminutes_engine/worker.py
  - engine/tests/test_metrics.py
  - engine/tests/test_recording_finish.py
  - ui/room-recorder/README.md
  - ui/room-recorder/src/App.tsx
  - ui/room-recorder/src/engine/http.ts
  - ui/room-recorder/src/engine/mock.ts
  - ui/room-recorder/src/engine/types.ts
  - ui/room-recorder/src/recorder/chunkStore.ts
  - ui/room-recorder/src/recorder/uploadQueue.ts
  - ui/room-recorder/tests/e2e/resilience.spec.ts
  - ui/room-recorder/tests/unit/chunkStore.test.ts
  - ui/room-recorder/tests/unit/uploadQueue.test.ts
review:
  passes:
    - "n": 1
      by: claude-code
      at: "2026-12-03T10:38:43Z"
      findings: 5
      tree: f92719a1693384e19e1afe533fdb3682d8655a6274eece663de754573b300fd8
    - "n": 2
      by: claude-code
      at: "2026-12-03T10:41:25Z"
      findings: 3
      tree: 4b417c85ba32a695de8745be1ebf995cfbf01638f1a310b6b13cdc88f5558ddb
    - "n": 3
      by: claude-code
      at: "2026-12-03T10:43:08Z"
      findings: 1
      tree: b2f2317ef8984b138dbb9b1dc361ee63013167a337d85cdd7e4a8bac222ffb5e
    - "n": 4
      by: claude-code
      at: "2026-12-03T10:43:38Z"
      findings: 0
      tree: b2f2317ef8984b138dbb9b1dc361ee63013167a337d85cdd7e4a8bac222ffb5e
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 38355
    summary: |-
      …e RFC 7518 Section 3.2.
          return self._jws.encode(

      tests/test_session_status.py::test_extend_requires_csrf_and_resets_idle
        /home/user/MindMinutes/engine/tests/test_session_status.py:44: DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in a future version. Use timezone-aware objects to represent datetimes in UTC: datetime.datetime.now(datetime.UTC).
          assert idle > datetime.utcnow() + timedelta(minutes=59)

      tests/test_session_status.py::test_extend_cannot_pass_absolute_limit
        /home/user/MindMinutes/engine/tests/test_session_status.py:51: DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in a future version. Use timezone-aware objects to represent datetimes in UTC: datetime.datetime.now(datetime.UTC).
          ws.expires_at = datetime.utcnow() + timedelta(minutes=2)

      tests/test_session_status.py::test_extend_cannot_pass_absolute_limit
        /home/user/MindMinutes/engine/tests/test_session_status.py:57: DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in a future version. Use timezone-aware objects to represent datetimes in UTC: datetime.datetime.now(datetime.UTC).
          s.query(WebSession).one().expires_at = datetime.utcnow() - timedelta(seconds=1)

      -- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/review-web


       Test Files  4 passed (4)
            Tests  24 passed (24)
         Start at  10:43:03
         Duration  1.09s (transform 325ms, setup 160ms, import 878ms, tests 498ms, environment 951ms)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  39 passed (39)
         Start at  10:43:07
         Duration  798ms (transform 144ms, setup 166ms, import 224ms, tests 122ms, environment 989ms)
    at: "2026-12-03T10:43:08Z"
    tree: b2f2317ef8984b138dbb9b1dc361ee63013167a337d85cdd7e4a8bac222ffb5e
  commits:
    - 03abf70
    - 09ebb39
    - 1959c49
    - 1d57235
    - 25d880d
    - 4b627d1
    - 4c0141e
    - 4cce800
    - 4faeed9
    - 54cd695
    - "7294225"
    - 7dc4c2b
    - 7e46a41
    - 7f996a8
    - 9693a76
    - b6916b9
    - cf82793
    - d942e83
    - e3183c6
    - ecca6ee
  acceptance:
    total: 5
    done: 5
---

## Objective
Sinyal "rekaman selesai" kini hanya di memori: engine mati saat rapat berakhir atau tablet di-reload = rekaman menggantung di status recording selamanya, tanpa job, tanpa alert, audio tidak ikut retensi. Ditemukan juga: tablet di-reload lalu "Mulai" lagi -> server mengembalikan rekaman aktif yang sama, perekam mulai dari seq 0, dan server membuang potongan baru sebagai unggahan ulang (audio hilang diam-diam). Solusi: niat selesai disimpan di IndexedDB dan dikirim antrean unggah setelah potongannya habis (tahan reload/jaringan putus); finish idempoten di engine; start mengembalikan nextSeq agar rekaman yang dilanjutkan tidak menimpa; metrik + alert rekaman tanpa potongan baru; CLI finish-recording untuk admin.

## Acceptance criteria
- [x] Given rapat selesai saat engine/jaringan mati atau tablet di-reload sebelum finish terkirim, when engine/jaringan kembali atau aplikasi dibuka lagi, then finish terkirim sendiri setelah semua potongan terunggah, dan rekaman diproses
- [x] Given finish terkirim dua kali (respons pertama hilang), when engine menerimanya lagi, then tidak ada job ganda dan respons tetap sukses; total berbeda ditolak 409
- [x] Given tablet di-reload di tengah rapat lalu Mulai lagi, when server mengembalikan rekaman aktif yang sama, then perekam melanjutkan dari nextSeq dan tidak ada potongan yang terbuang
- [x] Given rekaman berstatus recording tanpa potongan baru lebih dari 3 jam, when Prometheus scrape, then mm_recordings_stale > 0 dan alert mm-recording-stale menyala; runbook memberi langkah perbaikan
- [x] Given rekaman macet, when admin menjalankan mm-engine finish-recording --recording <id>, then rekaman diselesaikan dengan potongan yang diterima (ditolak bila urutan potongan bolong), tercatat di audit, job diproses

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes

## Evidence
<!-- Generated by aitk close. -->
- Check: `./scripts/check.sh` → exit 0 at 2026-12-03T10:43:08Z (38355 ms)
- Acceptance criteria: 5/5 satisfied
- Commits: 03abf70, 09ebb39, 1959c49, 1d57235, 25d880d, 4b627d1, 4c0141e, 4cce800, 4faeed9, 54cd695, 7294225, 7dc4c2b, 7e46a41, 7f996a8, 9693a76, b6916b9, cf82793, d942e83, e3183c6, ecca6ee
- Review pass 1 by claude-code: 5 findings
- Review pass 2 by claude-code: 3 findings
- Review pass 3 by claude-code: 1 findings
- Review pass 4 by claude-code: 0 findings
