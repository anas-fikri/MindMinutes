---
id: T-rh6j
title: 'Deploy: transkripsi nyata di stack Docker (model offline di /models, MM_ASR_THREADS bisa diatur, uji RTF di server pilo…'
status: todo
profile: standard
created: "2026-12-07T14:36:37Z"
updated: "2026-12-07T14:36:37Z"
created_by: claude-code
---

## Objective
(describe the outcome in one paragraph)

## Acceptance criteria
- [ ] Given stack Docker dengan MM_ASR=whisper dan model ter-mount read-only, when rekaman diproses, then worker tidak mengunduh apa pun dan transkrip Bahasa Indonesia terbentuk
- [ ] Given CT 8 vCPU, when MM_ASR_THREADS diatur, then worker memakai jumlah thread itu dan RTF tercatat di deploy/PROXMOX-LXC.md

## Risk
(Required for strict profile. Impact:, Security (STRIDE):, Rollback:, Validation:)

## Notes
