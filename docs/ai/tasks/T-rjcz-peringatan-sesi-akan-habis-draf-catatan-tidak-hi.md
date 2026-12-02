---
id: T-rjcz
title: Peringatan sesi akan habis + draf catatan tidak hilang
status: in_progress
profile: standard
created: "2026-12-02T19:33:33Z"
updated: "2026-12-02T19:41:17Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: e7d68c3adb873e273c125ae646b8fdb73f6d6ec3
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 26045
    summary: |-
      ........................................................................ [ 55%]
      ..........................................................               [100%]
      =============================== warnings summary ===============================
      tests/test_auth_oidc.py::test_tampered_id_tokens_rejected[hs256]
        /home/user/MindMinutes/engine/.venv/lib/python3.13/site-packages/jwt/api_jwt.py:149: InsecureKeyLengthWarning: The HMAC key is 10 bytes long, which is below the minimum recommended length of 32 bytes for SHA256. See RFC 7518 Section 3.2.
          return self._jws.encode(

      tests/test_session_status.py::test_extend_requires_csrf_and_resets_idle
        /home/user/MindMinutes/engine/tests/test_session_status.py:44: DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in a future version. Use timezone-aware objects to represent datetimes in UTC: datetime.datetime.now(datetime.UTC).
          assert idle > datetime.utcnow() + timedelta(minutes=59)

      -- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/review-web


       Test Files  4 passed (4)
            Tests  21 passed (21)
         Start at  19:40:05
         Duration  1.16s (transform 356ms, setup 145ms, import 989ms, tests 499ms, environment 989ms)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  19:40:09
         Duration  1.04s (transform 208ms, setup 261ms, import 318ms, tests 119ms, environment 1.46s)
    at: "2026-12-02T19:40:10Z"
    tree: c94305bf5c8e9eacfe181a6e36e8f324ef7b8926c9b31fdd57eb6d3aae277ad0
  audit:
    at: "2026-12-02T19:41:16Z"
    passed: true
    tree: 53cca136d56a5754dbca71f3257492466d8afcb787910ae991cdbec24c0e6d77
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
