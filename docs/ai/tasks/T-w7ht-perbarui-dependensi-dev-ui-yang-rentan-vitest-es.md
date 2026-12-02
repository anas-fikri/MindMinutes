---
id: T-w7ht
title: Perbarui dependensi dev UI yang rentan (vitest, esbuild, tinypool)
status: in_review
profile: standard
tags:
  - security
created: "2026-12-02T02:04:57Z"
updated: "2026-12-02T15:16:27Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: 16e4543aceecab5d44b2a4530db0df5462dc9cbe
review:
  passes:
    - "n": 1
      by: claude-code
      at: "2026-12-02T15:13:19Z"
      findings: 3
      tree: cf8d084587eab15473ac8ffee572d982aca548a97cd9ed9ec83ed2756f67af0e
    - "n": 2
      by: claude-code
      at: "2026-12-02T15:16:27Z"
      findings: 2
      tree: a4a1727fc33b2635137ebcf52e48a4937157b575f58b547d21eccd6c0100021e
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 29509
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
         Start at  15:16:12
         Duration  1.14s (transform 410ms, setup 190ms, import 829ms, tests 434ms, environment 919ms)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  15:16:16
         Duration  962ms (transform 201ms, setup 256ms, import 282ms, tests 150ms, environment 1.14s)
    at: "2026-12-02T15:16:17Z"
    tree: a4a1727fc33b2635137ebcf52e48a4937157b575f58b547d21eccd6c0100021e
---

## Objective
(describe the outcome in one paragraph)

## Acceptance criteria
- [ ] Given npm audit di ui/review-web dan ui/room-recorder, when dijalankan, then 0 kerentanan high/critical termasuk dependensi dev, dan unit test + e2e tetap lolos

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes
