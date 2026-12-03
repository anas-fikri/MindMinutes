---
id: T-c3x3
title: 'Stack deploy pilot: Docker Compose (PostgreSQL, engine, worker, Caddy) + bootstrap'
status: in_review
profile: standard
created: "2026-12-03T05:14:48Z"
updated: "2026-12-03T05:36:37Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: 471d05a374ff14cf07ff7641f89594c2714aae22
review:
  passes:
    - "n": 1
      by: claude-code
      at: "2026-12-03T05:31:39Z"
      findings: 7
      tree: 25c9edd3d53a0b275742be74208af18b720e5dfa692ae00849908094b8150b24
    - "n": 2
      by: claude-code
      at: "2026-12-03T05:33:30Z"
      findings: 2
      tree: 477289f9369c8d5737caaf1b724c9b5d8f855bf43ee4dcf7ff54fcb9a780b51d
    - "n": 3
      by: claude-code
      at: "2026-12-03T05:34:37Z"
      findings: 1
      tree: a086dc5c34f1f6d1e8cc25b34a15f80d45448e582d682bfaf165d5bbce3a5bb9
    - "n": 4
      by: claude-code
      at: "2026-12-03T05:34:54Z"
      findings: 0
      tree: a086dc5c34f1f6d1e8cc25b34a15f80d45448e582d682bfaf165d5bbce3a5bb9
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 28442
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
         Start at  05:36:32
         Duration  1.13s (transform 326ms, setup 168ms, import 918ms, tests 542ms, environment 1.01s)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  05:36:36
         Duration  806ms (transform 178ms, setup 199ms, import 237ms, tests 137ms, environment 1.01s)
    at: "2026-12-03T05:36:37Z"
    tree: 32061ef3e5265aa0a346dd4cebf28918aada80465cb08c3d9d62cae20e3f3bb9
  audit:
    at: "2026-12-03T05:25:21Z"
    passed: true
    tree: b97320596733d50a530b867be834db949356c5b99e83926ccfc9458ac72b0b7c
    results:
      - name: aitk secret scan (tracked files)
        exit_code: 0
---

## Objective
(describe the outcome in one paragraph)

## Acceptance criteria
- [ ] Given server dengan Docker, when docker compose up dengan .env dari gen-secrets, then PostgreSQL (DB utama + vault terpisah), migrasi, engine, worker, dan Caddy jalan sehat; review-web dan perekam tersaji lewat HTTPS dengan UI+API satu origin
- [ ] Given MM_REQUIRE_KEYS=1 tanpa MM_*_KEY, when engine start, then gagal dengan pesan jelas (kunci tidak dibuat diam-diam di volume data)
- [ ] Given stack baru, when bootstrap (allow-domain, daftar, grant-role --person email), then admin pertama bisa masuk; header keamanan (HSTS, CSP, nosniff, Permissions-Policy) ada di respons
- [ ] Given image engine, when dijalankan, then proses berjalan sebagai user non-root dan port engine/DB tidak diekspos ke host

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes
