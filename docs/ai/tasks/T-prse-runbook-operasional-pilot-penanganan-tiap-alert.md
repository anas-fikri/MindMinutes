---
id: T-prse
title: 'Runbook operasional pilot: penanganan tiap alert, insiden data (UU PDP), restore, rotasi kunci, upgrade/rollback, root …'
status: done
profile: standard
created: "2026-12-03T07:05:52Z"
updated: "2026-12-03T07:36:47Z"
closed: "2026-12-03T07:36:47Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: 6870da7f4c34c189ad6e67611f279bb15be067b8
paths:
  - deploy/README.md
  - deploy/RUNBOOK.md
  - deploy/backup.sh
  - deploy/restore.sh
  - engine/README.md
  - engine/src/mindminutes_engine/cli.py
  - engine/tests/test_deploy_cli.py
review:
  passes:
    - "n": 1
      by: claude-code
      at: "2026-12-03T07:17:19Z"
      findings: 14
      tree: b74221f0a33058a1b5e57fe8146daa8c17062b3806262c613e445fd137bbf997
    - "n": 2
      by: claude-code
      at: "2026-12-03T07:19:40Z"
      findings: 5
      tree: 6fcd0a23e1250f61b4d6120bdb101eebe80ecfaf5c11799a5bc2747d82081b7b
    - "n": 3
      by: claude-code
      at: "2026-12-03T07:20:58Z"
      findings: 2
      tree: 778e3be35baa5407d0c4287a4bad418c0c0d0ae6188728ac3fa3065e4cdbf4ba
    - "n": 4
      by: claude-code
      at: "2026-12-03T07:22:42Z"
      findings: 1
      tree: 7bcc403f6404b97f725ffd92e9bcf9dd08de0b1ed74fd3648ac65065974a8977
    - "n": 5
      by: claude-code
      at: "2026-12-03T07:25:56Z"
      findings: 2
      tree: 5930b8ed4df0eab1ffc81ba0eb9f2f96f4e248bb5148547b5a294a996b702357
    - "n": 6
      by: claude-code
      at: "2026-12-03T07:29:39Z"
      findings: 4
      tree: 513ce6a5551e63b5d30cc80b7239a83c5e5de09b9f0a0a0de607e9448e7662ee
    - "n": 7
      by: claude-code
      at: "2026-12-03T07:32:13Z"
      findings: 1
      tree: b69fd60ab2f1fe12315c17277b9a1cd875814b41a0eaa2acdd7d57b56661a6d2
    - "n": 8
      by: claude-code
      at: "2026-12-03T07:34:31Z"
      findings: 1
      tree: 05417c3104d887144afadd77289975fa562836ecb2ed515560aa642b2cf41a44
    - "n": 9
      by: claude-code
      at: "2026-12-03T07:35:52Z"
      findings: 1
      tree: 5de95aa3dbe93ebded89edfceae2ac3a4de620f2868f64a875b444f57e3247ca
    - "n": 10
      by: claude-code
      at: "2026-12-03T07:36:16Z"
      findings: 0
      tree: 5de95aa3dbe93ebded89edfceae2ac3a4de620f2868f64a875b444f57e3247ca
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 30708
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
         Start at  07:36:42
         Duration  1.16s (transform 349ms, setup 145ms, import 909ms, tests 593ms, environment 1.03s)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  07:36:46
         Duration  817ms (transform 169ms, setup 209ms, import 243ms, tests 123ms, environment 1.02s)
    at: "2026-12-03T07:36:47Z"
    tree: 5de95aa3dbe93ebded89edfceae2ac3a4de620f2868f64a875b444f57e3247ca
  commits:
    - 03abf70
    - 1959c49
    - 1d57235
    - 4b627d1
    - 54cd695
    - "7294225"
    - 9693a76
    - d7aee2a
    - d942e83
    - e3183c6
  acceptance:
    total: 4
    done: 4
---

## Objective
Admin server pilot punya satu dokumen tindakan (deploy/RUNBOOK.md) untuk setiap alert, insiden data pribadi sesuai UU PDP, restore, rotasi kunci (termasuk batasannya), upgrade/rollback, dan pemasangan root CA; setiap perintah di dalamnya sudah dijalankan di stack pilot. Insiden: revoke-sessions menerima email dan --all yang tercatat di audit.

## Acceptance criteria
- [x] Given alert dari Grafana, when admin membuka RUNBOOK.md, then ada bagian untuk kesembilan alert dengan dampak, langkah diagnosis, dan perbaikan yang perintahnya teruji
- [x] Given insiden data pribadi, when admin mengikuti runbook, then akses bisa dicabut (sesi satu orang lewat email, semua sesi, perangkat, peran) dengan jejak audit, bukti diamankan, DPO diberi tahu dengan tenggat 3x24 jam UU PDP
- [x] Given kebutuhan rotasi, when admin membaca tabel rotasi, then cara dan dampak tiap rahasia jelas, termasuk bahwa MM_STORAGE_KEY/MM_VAULT_KEY belum bisa dirotasi (task terpisah)
- [x] Given upgrade gagal, when admin mengikuti runbook, then ada langkah rollback untuk kasus migrasi belum dan sudah jalan

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes

## Evidence
<!-- Generated by aitk close. -->
- Check: `./scripts/check.sh` → exit 0 at 2026-12-03T07:36:47Z (30708 ms)
- Acceptance criteria: 4/4 satisfied
- Commits: 03abf70, 1959c49, 1d57235, 4b627d1, 54cd695, 7294225, 9693a76, d7aee2a, d942e83, e3183c6
- Review pass 1 by claude-code: 14 findings
- Review pass 2 by claude-code: 5 findings
- Review pass 3 by claude-code: 2 findings
- Review pass 4 by claude-code: 1 findings
- Review pass 5 by claude-code: 2 findings
- Review pass 6 by claude-code: 4 findings
- Review pass 7 by claude-code: 1 findings
- Review pass 8 by claude-code: 1 findings
- Review pass 9 by claude-code: 1 findings
- Review pass 10 by claude-code: 0 findings
