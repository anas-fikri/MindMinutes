---
id: T-ngs2
title: Warna manifest PWA perekam masih teal lama (theme_color/background_color)
status: in_review
profile: standard
tags:
  - bug
  - design
created: "2026-12-02T14:56:57Z"
updated: "2026-12-02T19:14:41Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: a5fe29ca091c2a24c78a8c674dc1c9f9c67f8290
review:
  passes:
    - "n": 1
      by: claude-code
      at: "2026-12-02T19:09:43Z"
      findings: 4
      tree: d37b8306339e5ea11b54e2baa1efd10dc8a5d9c3cb546fb8d2a1086a2bde38b4
    - "n": 2
      by: claude-code
      at: "2026-12-02T19:12:38Z"
      findings: 4
      tree: df69abdf67d97f11cf292ae98249360db8f9ca1cf832740a48763ac220835de1
    - "n": 3
      by: claude-code
      at: "2026-12-02T19:14:41Z"
      findings: 2
      tree: b2120171f3049f7c1edc9e4f6481b5425c1310a2178645ca425d764346f79b93
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 26708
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
         Start at  19:14:36
         Duration  949ms (transform 302ms, setup 135ms, import 689ms, tests 349ms, environment 859ms)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  19:14:40
         Duration  857ms (transform 181ms, setup 205ms, import 258ms, tests 122ms, environment 1.04s)
    at: "2026-12-02T19:14:41Z"
    tree: b2120171f3049f7c1edc9e4f6481b5425c1310a2178645ca425d764346f79b93
---

## Objective
(describe the outcome in one paragraph)

## Acceptance criteria
- [ ] Given build perekam, when manifest.webmanifest dibaca, then theme_color dan background_color memakai nilai token v0.4 (brand #1c2533, bg #ffffff), dan tes/cek manifest menjaganya

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes
