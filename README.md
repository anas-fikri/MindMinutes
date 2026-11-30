# MindMinutes

Aplikasi *minutes of meeting* untuk rapat berbahasa Indonesia (dengan sisipan Inggris): transkripsi, identifikasi pembicara, dan notulen terstruktur (keputusan, action item). Sifatnya:

- **Privacy-by-design**: UU PDP No. 27/2022, rekaman berbasis persetujuan semua peserta.
- **Minim AI**: logika deterministik dulu, AI hanya lokal.
- **Self-hosted tanpa biaya berulang**: hanya biaya server.

> Status: riset, desain, **perekam ruang rapat** (`ui/room-recorder`), **kerangka engine** (`engine/`), dan **web review notulen + Privasi Saya** (`ui/review-web`), sudah terintegrasi dan diuji end-to-end: login SSO → rekam dengan persetujuan → proses → review → terbit → hak subjek data. Fokus fase 1: **rapat di ruang rapat**.

## Keputusan utama

Daftar lengkap ada di [log keputusan](docs/architecture/keputusan.md).

| ID | Keputusan |
|---|---|
| D-001 | Tanpa biaya berulang, semua self-hosted & open-source |
| D-002 | Engine dan UI/UX dipisah. Kepatuhan PDP ditegakkan di Engine. |
| D-003 | Rekam hanya dengan persetujuan **semua** peserta hadir. Bila tidak, mode Catatan Manual. |
| D-004 | UI: React + TypeScript |
| D-005 | Ruang rapat dulu |
| D-006 | Minimalkan AI: rule engine + tombol Tandai + konfirmasi manusia. LLM lokal opsional, default OFF. |
| D-007 | Dukung campuran Bahasa Indonesia–Inggris |
| D-008 | Login SSO/OIDC pola BFF: cookie sesi HttpOnly, UI & API satu origin |

## Struktur repo: Engine dan UI/UX dipisah

| Folder | Isi | Pemilik |
|---|---|---|
| [`engine/`](engine/) | Layanan headless (FastAPI, kerangka v0.1): consent gate, ingest terenkripsi, pipeline ASR/diarization/identifikasi, rule engine, audit, retensi. Plus `experiments/` akurasi. | Tim engine |
| [`ui/`](ui/) | Client React: [`room-recorder/`](ui/room-recorder/) (PWA, scaffold v0.1), [`review-web/`](ui/review-web/) (review & terbit notulen + Privasi Saya, v0.2), konsol admin/DPO (belum), [`design-system/`](ui/design-system/) | Tim UI/UX |
| [`docs/architecture/`](docs/architecture/) | Batas & kontrak Engine ↔ UI, kebijakan AI, log keputusan | Bersama |
| [`docs/engine/`](docs/engine/) | Riset akurasi, hasil eksperimen, campuran bahasa | Tim engine |
| [`docs/ux/`](docs/ux/) | Kebutuhan UX + PDP, design system | Tim UI/UX |

## Mulai baca dari

1. [Log keputusan](docs/architecture/keputusan.md)
2. [Pemisahan Engine & UI/UX](docs/architecture/00-pemisahan-engine-dan-uiux.md)
3. [Kebijakan minimalisasi AI](docs/architecture/01-kebijakan-minimalisasi-ai.md)
4. [Riset akurasi ASR & identifikasi pembicara](docs/engine/01-riset-akurasi-asr-dan-identifikasi-pembicara.md)
5. [Hasil eksperimen engine](docs/engine/02-hasil-eksperimen.md)
6. [Campuran bahasa Indonesia–Inggris](docs/engine/03-campuran-bahasa-id-en.md)
7. [Kebutuhan UX: patuh PDP & mudah dipakai](docs/ux/01-kebutuhan-ux-pdp.md)
8. [Design system v0.2](docs/ux/02-design-system.md)
