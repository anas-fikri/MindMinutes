---
id: T-aqgs
title: 'Monitoring pilot: /metrics engine (HTTP, antrean job, DSR, disk, heartbeat worker) + Prometheus/Grafana profil compose …'
status: todo
profile: standard
created: "2026-12-03T06:00:00Z"
updated: "2026-12-03T06:00:00Z"
created_by: claude-code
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
