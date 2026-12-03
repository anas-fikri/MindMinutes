---
id: T-aqgs
title: 'Monitoring pilot: /metrics engine (HTTP, antrean job, DSR, disk, heartbeat worker) + Prometheus/Grafana profil compose …'
status: done
profile: lite
created: "2026-12-03T06:00:00Z"
updated: "2026-12-03T07:05:43Z"
closed: "2026-12-03T07:05:43Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: fe59b69f9bc3e05f0cb7ad33ccd68c2dce2400ab
paths:
  - deploy/monitoring/grafana/provisioning/alerting/rules.yaml
  - engine/src/mindminutes_engine/metrics.py
  - engine/tests/test_metrics.py
review:
  passes:
    - "n": 1
      by: claude-code
      at: "2026-12-03T06:41:49Z"
      findings: 6
      tree: 9c9813d2a4e1546c2d671824d15119e16f4899cd76971cf7f4d34c4da7de42b4
    - "n": 2
      by: claude-code
      at: "2026-12-03T06:44:18Z"
      findings: 1
      tree: e24daaff8ecdc3f20ce2b18eb1c7fe322eac29ae65c14635f44d6c651243c073
    - "n": 3
      by: claude-code
      at: "2026-12-03T06:51:27Z"
      findings: 1
      tree: 1eb22cb2a533511afd08938cfbd3e7cb18a354519c9981de05ae6f1668aa7b6a
    - "n": 4
      by: claude-code
      at: "2026-12-03T07:03:05Z"
      findings: 1
      tree: 0aaf53f39e6d59c625f0727a6c2d4783d161529cd728fafe82c9de3ecb82bdc6
    - "n": 5
      by: claude-code
      at: "2026-12-03T07:05:42Z"
      findings: 0
      tree: 0aaf53f39e6d59c625f0727a6c2d4783d161529cd728fafe82c9de3ecb82bdc6
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 31970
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
         Start at  07:03:00
         Duration  1.15s (transform 351ms, setup 181ms, import 945ms, tests 556ms, environment 1.02s)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  07:03:04
         Duration  828ms (transform 175ms, setup 243ms, import 262ms, tests 127ms, environment 1.08s)
    at: "2026-12-03T07:03:05Z"
    tree: 0aaf53f39e6d59c625f0727a6c2d4783d161529cd728fafe82c9de3ecb82bdc6
  commits:
    - "3166521"
    - 3a869f0
    - 48cdea7
    - a2fed25
    - c8e5232
    - fe59b69
  acceptance:
    total: 4
    done: 4
---

## Objective
Operator pilot tahu sistem rusak sebelum pengguna mengeluh: engine mengekspos /metrics internal (antrean job, DSR, disk, denyut worker, umur backup, HTTP), Prometheus + Grafana sebagai profil compose opsional dengan dasbor dan alert email lewat SMTP kantor, tanpa koneksi keluar dan tanpa data pribadi di metrik.

## Acceptance criteria
- [x] Given engine jalan, when GET /metrics di jaringan internal, then format Prometheus berisi mm_up, mm_jobs per status (nol tetap muncul), umur job, DSR terbuka/lewat tenggat, disk, denyut worker, umur backup, counter+histogram HTTP berlabel template rute; tanpa id/email/nama; DB mati = mm_up 0 (bukan scrape gagal)
- [x] Given akses dari luar lewat Caddy, when GET /metrics di kedua host, then 404
- [x] Given --profile monitoring, when up, then Prometheus men-scrape engine (target up), Grafana memuat datasource, dasbor, dan 9 aturan alert yang dievaluasi tanpa error; Grafana hanya di 127.0.0.1, menolak admin/admin, dan menolak start bila secret password tak terbaca
- [x] Given kondisi gagal (disk < 15%, backup belum pernah, worker mati), when aturan dievaluasi, then alert pending/firing dan dikirim ke contact point email-ops

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes

## Evidence
<!-- Generated by aitk close. -->
- Check: `./scripts/check.sh` → exit 0 at 2026-12-03T07:03:05Z (31970 ms)
- Acceptance criteria: 4/4 satisfied
- Commits: 3166521, 3a869f0, 48cdea7, a2fed25, c8e5232, fe59b69
- Review pass 1 by claude-code: 6 findings
- Review pass 2 by claude-code: 1 findings
- Review pass 3 by claude-code: 1 findings
- Review pass 4 by claude-code: 1 findings
- Review pass 5 by claude-code: 0 findings
