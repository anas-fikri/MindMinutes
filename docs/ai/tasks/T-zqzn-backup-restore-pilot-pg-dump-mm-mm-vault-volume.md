---
id: T-zqzn
title: 'Backup & restore pilot: pg_dump mm + mm_vault, volume data terenkripsi, drill restore teruji'
status: in_review
profile: standard
created: "2026-12-03T05:37:15Z"
updated: "2026-12-03T05:58:38Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: 49f6feb2d9a8b327f23de4caf4ab81fa3e385a84
review:
  passes:
    - "n": 1
      by: claude-code
      at: "2026-12-03T05:53:34Z"
      findings: 6
      tree: 064f824929c0a989aadd495994ca78edeb35f02156cf8d1d11a5b497deb6841a
    - "n": 2
      by: claude-code
      at: "2026-12-03T05:58:38Z"
      findings: 3
      tree: 487695685a0abf326303bdd78c54d1f7d904327fc3fee2e37f229b9a15acadfb
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 24620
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
         Start at  05:58:34
         Duration  1.10s (transform 339ms, setup 175ms, import 870ms, tests 521ms, environment 943ms)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  05:58:37
         Duration  733ms (transform 137ms, setup 159ms, import 200ms, tests 110ms, environment 924ms)
    at: "2026-12-03T05:58:38Z"
    tree: 487695685a0abf326303bdd78c54d1f7d904327fc3fee2e37f229b9a15acadfb
---

## Objective
Operator pilot bisa membuat backup harian terenkripsi (DB utama, vault, audio, sertifikat Caddy) dan memulihkannya ke stack kosong dengan satu perintah, dengan drill yang terbukti: data identik, admin bisa masuk, audit utuh, dan kunci aplikasi yang salah ketahuan.

## Acceptance criteria
- [ ] Given stack jalan dan backup.recipients berisi kunci publik age, when ./backup.sh, then terbentuk direktori backup berisi dump mm + mm_vault, volume data & caddy, semuanya terenkripsi age, dengan SHA256SUMS dan manifest; retensi MM_BACKUP_KEEP berlaku; backup setengah jadi tidak tertinggal
- [ ] Given semua volume dihapus (down -v), when ./restore.sh <backup> <kunci-privat> --yes, then isi tabel, audio, dan vektor sidik suara identik dengan sebelum backup, smoke lolos, admin bisa masuk, rantai audit utuh
- [ ] Given kunci privat salah, checksum rusak, atau tanpa --yes, when restore, then ditolak sebelum data apa pun dihapus
- [ ] Given .env berisi MM_STORAGE_KEY/MM_VAULT_KEY lain dari saat backup, when restore selesai, then mm-engine verify-keys gagal dengan pesan jelas (exit 1)

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes
