---
id: T-c3gd
title: Jalur operator/DPO untuk menarik persetujuan tetap (rekaman, sidik suara, ringkasan AI lokal) atas nama subjek pasca re…
status: todo
profile: standard
created: "2026-12-03T07:18:52Z"
updated: "2026-12-03T07:18:52Z"
created_by: claude-code
---

## Objective
Restore/rollback membatalkan penarikan persetujuan sesudah backup. recording_gate (consent.py) lalu menerima persetujuan rekaman lama, sehingga orang yang sudah menarik bisa terekam tanpa prompt. Perlu perintah CLI/konsol DPO untuk mencatat penarikan per tujuan (recording, voiceprint, local_ai_summary) dan jeda sidik suara (voiceprint_paused_at) atas nama subjek, tercatat di audit, berdasarkan ekspor audit sebelum restore. Ditemukan di review runbook T-prse.

## Acceptance criteria
- [ ] Given DSR diajukan sesudah backup lalu restore, when DPO mengimpor dsr-*.csv dari runbook, then permintaan muncul lagi dengan created_at/due_at asli dan tercatat di audit
- [ ] Given restore membatalkan penarikan, when DPO menjalankan jalur baru untuk subjek+tujuan, then state_of mengembalikan withdrawn, recording_gate menolak, dan audit mencatat pelaku DPO

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes
