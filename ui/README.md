# ui/ — Client MindMinutes

Semua antarmuka pengguna tinggal di sini: web app (review & publish MoM), perekam (mobile/desktop), dan konsol admin/DPO.

Aturan batas (lihat `docs/architecture/00-pemisahan-engine-dan-uiux.md`):

- UI **hanya** berbicara ke Engine lewat API/event `v1`. Tidak ada akses langsung ke database, model, atau penyimpanan audio.
- UI **bukan** batas keamanan/kepatuhan. Otorisasi, consent, retensi, dan penghapusan ditegakkan di Engine.
- UI tidak pernah menerima/menyimpan embedding atau voiceprint, hanya status & handle.
- Semua komponen mengikuti `docs/ux/02-design-system.md`.

Framework belum diputuskan (React vs Laravel/Blade). Lihat pertanyaan terbuka di design system.
