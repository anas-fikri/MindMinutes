---
id: T-rjcz
title: Peringatan sesi akan habis + draf catatan tidak hilang
status: in_review
profile: standard
created: "2026-12-02T19:33:33Z"
updated: "2026-12-02T19:49:49Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: e7d68c3adb873e273c125ae646b8fdb73f6d6ec3
review:
  passes:
    - "n": 1
      by: claude-code
      at: "2026-12-02T19:46:50Z"
      findings: 9
      tree: 00fa5cd9c818d77cac0141f9ec06a892b8a33abd5ab7374024f2e282299f1e66
    - "n": 2
      by: claude-code
      at: "2026-12-02T19:49:49Z"
      findings: 3
      tree: 65f435a4b3158e01dfaf9131df1fe4af58033e44142bd319adb073358369a216
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 27029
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
         Start at  19:49:44
         Duration  1.24s (transform 334ms, setup 172ms, import 942ms, tests 597ms, environment 1.06s)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  19:49:48
         Duration  862ms (transform 195ms, setup 206ms, import 274ms, tests 142ms, environment 1.04s)
    at: "2026-12-02T19:49:49Z"
    tree: 65f435a4b3158e01dfaf9131df1fe4af58033e44142bd319adb073358369a216
  audit:
    at: "2026-12-02T19:46:34Z"
    passed: true
    tree: 00fa5cd9c818d77cac0141f9ec06a892b8a33abd5ab7374024f2e282299f1e66
    results:
      - name: aitk secret scan (tracked files)
        exit_code: 0
---

## Objective
(describe the outcome in one paragraph)

## Acceptance criteria
- [ ] Given sesi cookie tinggal <=5 menit (idle atau absolut), when pengguna di aplikasi, then dialog peringatan dengan hitung mundur, 'Tetap masuk' memperpanjang sesi (bila belum melewati batas absolut) dan 'Keluar'
- [ ] Given status sesi dicek, when GET /auth/session, then engine mengembalikan waktu habis idle & absolut tanpa memperpanjang sesi; POST /auth/session/extend (CSRF) memperpanjang idle
- [ ] Given notulis mengetik catatan review, when berhenti mengetik beberapa detik, then catatan tersimpan ke server tanpa perlu blur
- [ ] Given sesi sudah habis, when request berikutnya 401, then layar meminta masuk lagi dengan pesan sesi berakhir dan kembali ke halaman yang sama setelah masuk

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes

## Security checklist (OWASP ASVS 4.0.3)
<!-- Check each item when verified, or write "N/A: <reason>" after the text and check it. -->
- [ ] V1 Architecture: trust boundaries and the components handling sensitive data are identified for this change
- [ ] V2 Authentication: credentials are verified server-side; no default, hard-coded, or weak secrets
- [ ] V3 Session management: session tokens are random, protected, invalidated on logout and expiry
- [ ] V4 Access control: every endpoint/action checks authorization server-side, deny by default (no IDOR)
- [ ] V5 Validation, sanitization and encoding: all input validated; output encoded; no injection (SQL, OS, template)
- [ ] V6 Stored cryptography: sensitive data at rest uses approved algorithms; keys are not in the code
- [ ] V7 Error handling and logging: errors reveal no internals; security events are logged without secrets
- [ ] V8 Data protection: personal/sensitive data is minimized, not cached or logged, and removable
- [ ] V9 Communication: TLS for all external traffic; certificates validated
- [ ] V10 Malicious code: no backdoors, time bombs, or unexplained network calls; dependencies are trusted
- [ ] V11 Business logic: flows cannot be abused (limits, ordering, replay, race conditions)
- [ ] V12 Files and resources: uploads are type/size limited and stored safely; no path traversal or SSRF
- [ ] V13 API and web service: API inputs/outputs are schema-validated; CORS and rate limits are deliberate
- [ ] V14 Configuration: secure defaults, security headers, no debug in production, dependencies up to date
