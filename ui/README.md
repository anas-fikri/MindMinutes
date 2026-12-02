# ui/ — Client MindMinutes (React)

Semua antarmuka pengguna tinggal di sini, dibangun dengan **React + TypeScript** (D-004):

| Aplikasi | Pengguna | Catatan |
|---|---|---|
| **Room recorder** (PWA, mode kiosk) — [`room-recorder/`](room-recorder/) | Notulis di ruang rapat | **Scaffold v0.1 jalan** (mock engine, 25 unit test + e2e/axe). Prioritas pertama (D-005). Consent check-in, rekam, tombol Tandai, Catatan Manual. |
| **Aplikasi web** — [`review-web/`](review-web/) | Semua karyawan; notulis; Admin TI; DPO | **v0.4 jalan** (16 unit test + e2e/axe + integrasi email & SSO; tampilan "dokumen kerja" tanpa pola template AI, design system §4.25). Masuk/daftar email + batas domain (SSO opsional), review & terbit notulen, **Privasi Saya**, **konsol DPO** (DSR + SLA, audit) dan **konsol Admin** (pengguna, peran, domain, perangkat, glosarium, retensi), menu sesuai peran (D-010). **Wizard sidik suara** (v0.3.1). Belum: "Tugas saya". |

Design system: `ui/design-system/` (token terang/gelap, CSS komponen, tipe props React, panduan & preview per komponen). Kedua aplikasi men-generate CSS token dari `ui/design-system/build-tokens.mjs` (satu sumber). Logika meter kualitas audio (DSP murni) ada di `ui/shared/audio/quality.ts`, dipakai perekam dan wizard sidik suara. Stack (semua gratis, lihat `docs/ux/02-design-system.md` §2): Vite, Radix UI Primitives, lucide-react, CSS variables + CSS Modules, Storybook, axe-core + Playwright, react-i18next.

## Aturan batas

Detailnya di `docs/architecture/00-pemisahan-engine-dan-uiux.md`.

- UI **hanya** berbicara ke Engine lewat API/event `v1`. Tidak ada akses langsung ke database, model, atau penyimpanan audio.
- UI **bukan** batas keamanan/kepatuhan. Otorisasi, persetujuan, retensi, dan penghapusan ditegakkan di Engine. Contoh: engine menolak memulai rekaman bila ada peserta yang belum setuju.
- UI tidak pernah menerima/menyimpan embedding atau voiceprint, hanya status & handle.
- UI tidak memanggil model AI apa pun. Kandidat keputusan/tugas datang dari rule engine di Engine, lengkap dengan alasannya.
- Semua komponen mengikuti design system. Token domain (`recording`, `privacy`, `unknown`, `ai`) dikunci maknanya.
