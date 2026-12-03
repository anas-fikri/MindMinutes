---
id: T-aqgs
title: 'Monitoring pilot: /metrics engine (HTTP, antrean job, DSR, disk, heartbeat worker) + Prometheus/Grafana profil compose …'
status: in_review
profile: standard
created: "2026-12-03T06:00:00Z"
updated: "2026-12-03T06:41:49Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: fe59b69f9bc3e05f0cb7ad33ccd68c2dce2400ab
review:
  passes:
    - "n": 1
      by: claude-code
      at: "2026-12-03T06:41:49Z"
      findings: 6
      tree: 9c9813d2a4e1546c2d671824d15119e16f4899cd76971cf7f4d34c4da7de42b4
---

## Objective
Operator pilot tahu sistem rusak sebelum pengguna mengeluh: engine mengekspos /metrics internal (antrean job, DSR, disk, denyut worker, umur backup, HTTP), Prometheus + Grafana sebagai profil compose opsional dengan dasbor dan alert email lewat SMTP kantor, tanpa koneksi keluar dan tanpa data pribadi di metrik.

## Acceptance criteria
- [ ] Given engine jalan, when GET /metrics di jaringan internal, then format Prometheus berisi mm_up, mm_jobs per status (nol tetap muncul), umur job, DSR terbuka/lewat tenggat, disk, denyut worker, umur backup, counter+histogram HTTP berlabel template rute; tanpa id/email/nama; DB mati = mm_up 0 (bukan scrape gagal)
- [ ] Given akses dari luar lewat Caddy, when GET /metrics di kedua host, then 404
- [ ] Given --profile monitoring, when up, then Prometheus men-scrape engine (target up), Grafana memuat datasource, dasbor, dan 9 aturan alert yang dievaluasi tanpa error; Grafana hanya di 127.0.0.1, menolak admin/admin, dan menolak start bila secret password tak terbaca
- [ ] Given kondisi gagal (disk < 15%, backup belum pernah, worker mati), when aturan dievaluasi, then alert pending/firing dan dikirim ke contact point email-ops

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes
