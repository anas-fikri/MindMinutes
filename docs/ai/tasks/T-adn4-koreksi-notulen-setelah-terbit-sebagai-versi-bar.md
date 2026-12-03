---
id: T-adn4
title: Koreksi notulen setelah terbit sebagai versi baru
status: in_progress
profile: standard
created: "2026-12-03T01:15:39Z"
updated: "2026-12-03T01:21:37Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: c3a72d70c66317c516a0a6ab32d0692ed382104a
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 34176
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
         Start at  01:21:28
         Duration  1.20s (transform 359ms, setup 175ms, import 959ms, tests 588ms, environment 1.04s)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  01:21:34
         Duration  1.04s (transform 174ms, setup 264ms, import 276ms, tests 113ms, environment 1.49s)
    at: "2026-12-03T01:21:35Z"
    tree: b4f3822e4800beb941fb702f856dea0581a372a5b417a7b6c866241da8d9b13f
  audit:
    at: "2026-12-03T01:21:36Z"
    passed: true
    tree: b4f3822e4800beb941fb702f856dea0581a372a5b417a7b6c866241da8d9b13f
    results:
      - name: aitk secret scan (tracked files)
        exit_code: 0
---

## Objective
(describe the outcome in one paragraph)

## Acceptance criteria
- [ ] Given notulen terbit dan pengguna adalah organizer, when memilih Koreksi notulen, then rapat kembali bisa direview, peserta tetap melihat versi terakhir yang terbit, dan aksi tercatat di audit
- [ ] Given rapat sedang dikoreksi, when terbit ulang tanpa catatan koreksi (>=10 karakter), then ditolak 422 correction_note_required; dengan catatan, then versi N+1 terbit dengan catatan koreksi di snapshot dan audit
- [ ] Given peserta membuka notulen, when ada lebih dari satu versi, then terlihat catatan koreksi versi terbaru dan riwayat versi yang bisa dibuka satu per satu
- [ ] Given bukan organizer atau notulen belum terbit, when POST reopen, then 403/409

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes
