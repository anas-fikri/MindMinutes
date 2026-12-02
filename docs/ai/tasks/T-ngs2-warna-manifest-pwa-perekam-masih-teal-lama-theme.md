---
id: T-ngs2
title: Warna manifest PWA perekam masih teal lama (theme_color/background_color)
status: in_progress
profile: standard
tags:
  - bug
  - design
created: "2026-12-02T14:56:57Z"
updated: "2026-12-02T19:03:43Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: a5fe29ca091c2a24c78a8c674dc1c9f9c67f8290
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 27432
    summary: |-
      ........................................................................ [ 57%]
      ......................................................                   [100%]
      =============================== warnings summary ===============================
      tests/test_auth_oidc.py::test_tampered_id_tokens_rejected[hs256]
        /home/user/MindMinutes/engine/.venv/lib/python3.13/site-packages/jwt/api_jwt.py:149: InsecureKeyLengthWarning: The HMAC key is 10 bytes long, which is below the minimum recommended length of 32 bytes for SHA256. See RFC 7518 Section 3.2.
          return self._jws.encode(

      -- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/review-web


       Test Files  3 passed (3)
            Tests  16 passed (16)
         Start at  19:03:38
         Duration  1.15s (transform 382ms, setup 221ms, import 780ms, tests 339ms, environment 1.22s)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  19:03:42
         Duration  935ms (transform 157ms, setup 227ms, import 272ms, tests 124ms, environment 1.23s)
    at: "2026-12-02T19:03:43Z"
    tree: 3297e333bb1b75b5fec2147fa8ccba933895363e8555fc101530e095dfb15992
---

## Objective
(describe the outcome in one paragraph)

## Acceptance criteria
- [ ] Given build perekam, when manifest.webmanifest dibaca, then theme_color dan background_color memakai nilai token v0.4 (brand #1c2533, bg #ffffff), dan tes/cek manifest menjaganya

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes
