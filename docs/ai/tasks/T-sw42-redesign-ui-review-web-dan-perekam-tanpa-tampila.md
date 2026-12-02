---
id: T-sw42
title: Redesign UI review-web dan perekam tanpa tampilan template AI
status: in_review
profile: standard
tags:
  - design
created: "2026-12-02T01:45:26Z"
updated: "2026-12-02T02:17:33Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: 29202453263329cb07e26775385ff167487515ed
review:
  passes:
    - "n": 1
      by: claude-code
      at: "2026-12-02T02:15:26Z"
      findings: 8
      tree: e72443d40a51dfd4f70ea08a482ba5d43a01124009aba58e6216410134fec849
    - "n": 2
      by: claude-code
      at: "2026-12-02T02:17:33Z"
      findings: 2
      tree: e72443d40a51dfd4f70ea08a482ba5d43a01124009aba58e6216410134fec849
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 23259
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

       RUN  v2.1.9 /home/user/MindMinutes/ui/review-web

       ✓ tests/unit/queue.test.ts (6 tests) 27ms
       ✓ tests/unit/candidate-card.test.tsx (4 tests) 120ms
       ✓ tests/unit/console.test.tsx (6 tests) 176ms

       Test Files  3 passed (3)
            Tests  16 passed (16)
         Start at  02:01:48
         Duration  853ms (transform 199ms, setup 104ms, collect 547ms, tests 323ms, environment 698ms, prepare 130ms)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v2.1.9 /home/user/MindMinutes/ui/room-recorder

       ✓ tests/unit/machine.test.ts (7 tests) 3ms
       ✓ tests/unit/uploadQueue.test.ts (4 tests) 5ms
       ✓ tests/unit/quality.test.ts (8 tests) 11ms
       ✓ tests/unit/chunkStore.test.ts (3 tests) 21ms
       ✓ tests/unit/consent.test.tsx (3 tests) 60ms

       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  02:01:51
         Duration  949ms (transform 121ms, setup 159ms, collect 213ms, tests 99ms, environment 927ms, prepare 197ms)
    at: "2026-12-02T02:01:52Z"
    tree: 77a083a7d5e9f7139d6184430da7e8c0a8b890946bedeadb62992d7d530de727
---

## Objective
(describe the outcome in one paragraph)

## Acceptance criteria
- [x] Given layar review-web (masuk, rapat, review, Privasi Saya, wizard, DPO, Admin), when dirender, then tidak ada garis aksen kiri, kartu di dalam kartu, ikon dekoratif di judul bagian, atau paragraf intro di bawah H1
- [x] Given status di tabel dan daftar, when ditampilkan, then berupa teks + titik kecil; pil hanya untuk status yang butuh tindakan (terlambat/tenggat dekat, mode demo)
- [x] Given halaman masuk, when dibuka di desktop, then rata kiri dengan konteks produk, bukan kartu di tengah layar kosong
- [x] Given aitk slop pada file yang berubah, when dijalankan, then 0 temuan
- [x] Given e2e mock + axe (terang/gelap, 390 px) dan ./scripts/check.sh, when dijalankan, then semua lolos

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes
