---
id: T-w7ht
title: Perbarui dependensi dev UI yang rentan (vitest, esbuild, tinypool)
status: in_progress
profile: standard
tags:
  - security
created: "2026-12-02T02:04:57Z"
updated: "2026-12-02T14:57:51Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: 16e4543aceecab5d44b2a4530db0df5462dc9cbe
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 31781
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
         Start at  14:57:46
         Duration  935ms (transform 333ms, setup 129ms, import 676ms, tests 344ms, environment 850ms)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  14:57:50
         Duration  1.04s (transform 221ms, setup 236ms, import 301ms, tests 137ms, environment 1.09s)
    at: "2026-12-02T14:57:51Z"
    tree: fd397256ea750d24f27bf22dd98aef3520bb04f537018a50d73e98100cf36715
---

## Objective
(describe the outcome in one paragraph)

## Acceptance criteria
- [ ] Given npm audit di ui/review-web dan ui/room-recorder, when dijalankan, then 0 kerentanan high/critical termasuk dependensi dev, dan unit test + e2e tetap lolos

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes
