---
id: T-sw42
title: Redesign UI review-web dan perekam tanpa tampilan template AI
status: done
profile: standard
tags:
  - design
created: "2026-12-02T01:45:26Z"
updated: "2026-12-02T02:19:52Z"
closed: "2026-12-02T02:19:52Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: 29202453263329cb07e26775385ff167487515ed
paths:
  - README.md
  - docs/ux/02-design-system.md
  - scripts/check.sh
  - ui/README.md
  - ui/design-system/README.md
  - ui/design-system/components/ConsentGate/preview.html
  - ui/design-system/components/DSRQueue/preview.html
  - ui/design-system/components/bundle.css
  - ui/design-system/tokens.json
  - ui/review-web/README.md
  - ui/review-web/package-lock.json
  - ui/review-web/package.json
  - ui/review-web/src/App.tsx
  - ui/review-web/src/components/CandidateCard.tsx
  - ui/review-web/src/components/Queue.tsx
  - ui/review-web/src/components/Transcript.tsx
  - ui/review-web/src/components/common.tsx
  - ui/review-web/src/components/console.tsx
  - ui/review-web/src/i18n/id.json
  - ui/review-web/src/main.tsx
  - ui/review-web/src/review/queue.ts
  - ui/review-web/src/screens/AdminConsole.tsx
  - ui/review-web/src/screens/AuthScreen.tsx
  - ui/review-web/src/screens/DpoConsole.tsx
  - ui/review-web/src/screens/PrivacyCenter.tsx
  - ui/review-web/src/screens/ReviewScreen.tsx
  - ui/review-web/src/screens/Screens.tsx
  - ui/review-web/src/screens/VoiceEnrollment.tsx
  - ui/review-web/src/styles/app.css
  - ui/review-web/tests/e2e/integration.spec.ts
  - ui/review-web/tests/e2e/privacy.spec.ts
  - ui/review-web/tests/e2e/review.spec.ts
  - ui/room-recorder/package-lock.json
  - ui/room-recorder/package.json
  - ui/room-recorder/src/App.tsx
  - ui/room-recorder/src/components/ConsentCheckIn.tsx
  - ui/room-recorder/src/components/Dialogs.tsx
  - ui/room-recorder/src/components/basics.tsx
  - ui/room-recorder/src/i18n/id.json
  - ui/room-recorder/src/main.tsx
  - ui/room-recorder/src/screens/CheckInScreen.tsx
  - ui/room-recorder/src/screens/ManualAndDone.tsx
  - ui/room-recorder/src/screens/MeetingPicker.tsx
  - ui/room-recorder/src/screens/RecorderScreen.tsx
  - ui/room-recorder/src/styles/app.css
  - ui/room-recorder/tests/e2e/integration.spec.ts
  - ui/room-recorder/tests/e2e/recorder.spec.ts
  - ui/room-recorder/tests/unit/consent.test.tsx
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
    - "n": 3
      by: claude-code
      at: "2026-12-02T02:19:02Z"
      findings: 1
      tree: 1edf753db5aa01ac5defb7baae6e631485f31a7a9b14683e52178ba1a6fdb813
    - "n": 4
      by: claude-code
      at: "2026-12-02T02:19:26Z"
      findings: 0
      tree: 3c268040c450b9918996bc45d98eb0e33d9c55ab8d3c8f4c715583e65b9b5ebb
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 26688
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

       ✓ tests/unit/queue.test.ts (6 tests) 30ms
       ✓ tests/unit/candidate-card.test.tsx (4 tests) 115ms
       ✓ tests/unit/console.test.tsx (6 tests) 217ms

       Test Files  3 passed (3)
            Tests  16 passed (16)
         Start at  02:19:48
         Duration  1.00s (transform 222ms, setup 127ms, collect 605ms, tests 362ms, environment 900ms, prepare 140ms)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v2.1.9 /home/user/MindMinutes/ui/room-recorder

       ✓ tests/unit/machine.test.ts (7 tests) 4ms
       ✓ tests/unit/uploadQueue.test.ts (4 tests) 11ms
       ✓ tests/unit/quality.test.ts (8 tests) 17ms
       ✓ tests/unit/chunkStore.test.ts (3 tests) 20ms
       ✓ tests/unit/consent.test.tsx (3 tests) 63ms

       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  02:19:51
         Duration  1.04s (transform 153ms, setup 164ms, collect 225ms, tests 115ms, environment 1.07s, prepare 204ms)
    at: "2026-12-02T02:19:52Z"
    tree: 3c268040c450b9918996bc45d98eb0e33d9c55ab8d3c8f4c715583e65b9b5ebb
  commits:
    - 426a0dd
    - 50fe377
    - 9273ffe
    - be8dae4
    - cdbf85f
  acceptance:
    total: 5
    done: 5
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

## Evidence
<!-- Generated by aitk close. -->
- Check: `./scripts/check.sh` → exit 0 at 2026-12-02T02:19:52Z (26688 ms)
- Acceptance criteria: 5/5 satisfied
- Commits: 426a0dd, 50fe377, 9273ffe, be8dae4, cdbf85f
- Review pass 1 by claude-code: 8 findings
- Review pass 2 by claude-code: 2 findings
- Review pass 3 by claude-code: 1 findings
- Review pass 4 by claude-code: 0 findings
