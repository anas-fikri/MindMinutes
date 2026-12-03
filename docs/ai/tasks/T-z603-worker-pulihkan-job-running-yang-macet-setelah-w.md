---
id: T-z603
title: 'Worker: pulihkan job ''running'' yang macet setelah worker crash/restart (claim hanya ambil queued)'
status: in_review
profile: standard
created: "2026-12-03T05:52:57Z"
updated: "2026-12-03T09:11:22Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: b6916b9d397ebcfcc120fd435851a35cb9c98e08
review:
  passes:
    - "n": 1
      by: claude-code
      at: "2026-12-03T09:04:18Z"
      findings: 7
      tree: 333469765ada8c9cbf03411bd602dcbfeb969f18b008237d368ac28cb38b987e
    - "n": 2
      by: claude-code
      at: "2026-12-03T09:09:44Z"
      findings: 2
      tree: 90248807e8fa504c7c79ec91907f87f3bd5dbb73d9c702a6590a888ec9579538
    - "n": 3
      by: claude-code
      at: "2026-12-03T09:10:45Z"
      findings: 0
      tree: 90248807e8fa504c7c79ec91907f87f3bd5dbb73d9c702a6590a888ec9579538
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 36765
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
         Start at  09:11:17
         Duration  1.18s (transform 402ms, setup 160ms, import 951ms, tests 560ms, environment 1.03s)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  09:11:21
         Duration  814ms (transform 169ms, setup 194ms, import 256ms, tests 130ms, environment 978ms)
    at: "2026-12-03T09:11:22Z"
    tree: 90248807e8fa504c7c79ec91907f87f3bd5dbb73d9c702a6590a888ec9579538
---

## Objective
Job yang berstatus running saat worker crash/di-restart/OOM kini macet selamanya: claim hanya mengambil queued, dan admin harus UPDATE manual. Solusi: lease. Claim menulis lease_until dan token klaim; thread denyut worker memperpanjang lease job yang sedang dikerjakan; claim juga mengambil job running yang lease-nya habis (atau NULL, dari versi lama). Penyelesaian/retry dipagari token sehingga worker yang kehilangan lease tidak menimpa hasil worker lain. Job yang terus menjatuhkan worker berhenti di MAX_ATTEMPTS menjadi failed (rapat ikut failed). updated_at tetap = waktu klaim agar alert mm-job-stuck tetap menangkap job yang hidup tapi hang.

## Acceptance criteria
- [x] Given job running dengan lease habis (worker mati), when worker berikutnya claim, then job itu diproses ulang dan selesai tanpa SQL manual; job running tanpa lease (data versi lama) juga diambil
- [x] Given job yang lease-nya masih berlaku (sedang dikerjakan, denyut memperpanjang), when worker lain claim, then job tidak diambil dua kali dan updated_at tidak berubah (alert mm-job-stuck tetap bekerja)
- [x] Given worker kehilangan lease lalu job diambil worker lain, when worker lama selesai, then hasilnya dibatalkan (tidak menimpa) dan tercatat di log
- [x] Given job yang terus menjatuhkan worker, when attempts mencapai MAX_ATTEMPTS, then job failed, rekaman dan rapat failed, tercatat di audit
- [x] Given backup dari skema sebelum 0007, when restore.sh dijalankan, then restore selesai, migrate naik ke 0007, smoke lolos
- [x] Given stack compose, when worker dibunuh (docker kill) di tengah job, then setelah restart job selesai sendiri; runbook diperbarui (langkah SQL manual dihapus)

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes
