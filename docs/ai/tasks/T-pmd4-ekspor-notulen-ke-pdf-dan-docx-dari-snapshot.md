---
id: T-pmd4
title: Ekspor notulen ke PDF dan DOCX dari snapshot
status: in_progress
profile: standard
created: "2026-12-03T04:17:52Z"
updated: "2026-12-03T04:22:55Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: e30fc4580284356daa6c348445d3becbdd382ac2
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 37075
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
         Start at  04:22:45
         Duration  1.91s (transform 514ms, setup 268ms, import 1.10s, tests 618ms, environment 2.74s)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  04:22:52
         Duration  1.06s (transform 209ms, setup 327ms, import 316ms, tests 138ms, environment 1.44s)
    at: "2026-12-03T04:22:53Z"
    tree: 381da97a3914dfc1c7d7ed5a9a230544f28f38d8364baf041d64df56e7860267
  audit:
    at: "2026-12-03T04:22:53Z"
    passed: true
    tree: 381da97a3914dfc1c7d7ed5a9a230544f28f38d8364baf041d64df56e7860267
    results:
      - name: aitk secret scan (tracked files)
        exit_code: 0
---

## Objective
(describe the outcome in one paragraph)

## Acceptance criteria
- [ ] Given notulen terbit, when organizer atau peserta meminta ekspor PDF/DOCX (versi terbaru atau versi tertentu), then berkas berisi judul, waktu, ruang, peserta, keputusan, tugas (PIC, tenggat), catatan, versi, penerbit dan catatan koreksi bila ada
- [ ] Given bukan peserta atau versi tidak ada, when meminta ekspor, then 403/404; format selain pdf/docx 422
- [ ] Given ekspor berhasil, when audit dibuka, then tercatat minutes.exported (format, versi) dan muncul di riwayat akses peserta
- [ ] Given halaman notulen, when pengguna memilih Unduh PDF/DOCX, then berkas terunduh dengan nama rapat dan versi

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes
