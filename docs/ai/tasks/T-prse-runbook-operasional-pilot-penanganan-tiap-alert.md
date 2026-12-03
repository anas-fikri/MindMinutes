---
id: T-prse
title: 'Runbook operasional pilot: penanganan tiap alert, insiden data (UU PDP), restore, rotasi kunci, upgrade/rollback, root …'
status: in_progress
profile: standard
created: "2026-12-03T07:05:52Z"
updated: "2026-12-03T07:09:26Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: 6870da7f4c34c189ad6e67611f279bb15be067b8
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 32088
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
         Start at  07:09:21
         Duration  1.19s (transform 434ms, setup 163ms, import 988ms, tests 554ms, environment 1.01s)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  07:09:25
         Duration  878ms (transform 201ms, setup 216ms, import 276ms, tests 177ms, environment 1.09s)
    at: "2026-12-03T07:09:26Z"
    tree: 27180095e290e97196bb671742b6ec3ae951468fc955e9b3df4edd7ac16f75db
---

## Objective
Admin server pilot punya satu dokumen tindakan (deploy/RUNBOOK.md) untuk setiap alert, insiden data pribadi sesuai UU PDP, restore, rotasi kunci (termasuk batasannya), upgrade/rollback, dan pemasangan root CA; setiap perintah di dalamnya sudah dijalankan di stack pilot. Insiden: revoke-sessions menerima email dan --all yang tercatat di audit.

## Acceptance criteria
- [ ] Given alert dari Grafana, when admin membuka RUNBOOK.md, then ada bagian untuk kesembilan alert dengan dampak, langkah diagnosis, dan perbaikan yang perintahnya teruji
- [ ] Given insiden data pribadi, when admin mengikuti runbook, then akses bisa dicabut (sesi satu orang lewat email, semua sesi, perangkat, peran) dengan jejak audit, bukti diamankan, DPO diberi tahu dengan tenggat 3x24 jam UU PDP
- [ ] Given kebutuhan rotasi, when admin membaca tabel rotasi, then cara dan dampak tiap rahasia jelas, termasuk bahwa MM_STORAGE_KEY/MM_VAULT_KEY belum bisa dirotasi (task terpisah)
- [ ] Given upgrade gagal, when admin mengikuti runbook, then ada langkah rollback untuk kasus migrasi belum dan sudah jalan

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes
