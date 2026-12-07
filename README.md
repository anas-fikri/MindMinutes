# MindMinutes

Aplikasi *minutes of meeting* untuk rapat berbahasa Indonesia (dengan sisipan Inggris): transkripsi, identifikasi pembicara, dan notulen terstruktur (keputusan, action item). Sifatnya:

- **Privacy-by-design**: UU PDP No. 27/2022, rekaman berbasis persetujuan semua peserta.
- **Minim AI**: logika deterministik dulu, AI hanya lokal.
- **Self-hosted tanpa biaya berulang**: hanya biaya server.

> Status: riset, desain, **perekam ruang rapat** (`ui/room-recorder`), **kerangka engine** (`engine/`), dan **aplikasi web** (`ui/review-web`: review notulen, Privasi Saya, konsol Admin & DPO), sudah terintegrasi dan diuji end-to-end: masuk dengan email kantor (atau SSO) → rekam dengan persetujuan → proses → review → terbit → hak subjek data → DPO menjawab dalam tenggat. Sidik suara bisa didaftarkan sendiri lewat wizard di aplikasi web. Fokus fase 1: **rapat di ruang rapat**. Berikutnya: pilot 6 minggu di CT Proxmox khusus ([rencana pilot](docs/bisnis/03-rencana-pilot.md)); transkripsi nyata di stack Docker masih dikerjakan (T-rh6j).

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
| D-008 | SSO/OIDC (opsional) pola BFF: cookie sesi HttpOnly, UI & API satu origin |
| D-009 | Masuk/daftar dengan email kantor + batasan domain (jalur utama) |
| D-010 | Satu aplikasi web, menu sesuai peran; admin ≠ DPO (pemisahan tugas) |
| D-011 | Pilot satu server on-premise dengan Docker Compose |
| D-012 | Email lewat server email kantor (SMTP 465, TLS) |
| D-013 | Pilot di CT Proxmox khusus MindMinutes, firewall hanya 443/22 |

## Struktur repo: Engine dan UI/UX dipisah

| Folder | Isi | Pemilik |
|---|---|---|
| [`engine/`](engine/) | Layanan headless (FastAPI, kerangka v0.1): consent gate, ingest terenkripsi, pipeline ASR/diarization/identifikasi, rule engine, audit, retensi. Plus `experiments/` akurasi. | Tim engine |
| [`ui/`](ui/) | Client React: [`room-recorder/`](ui/room-recorder/) (PWA, scaffold v0.1), [`review-web/`](ui/review-web/) (aplikasi web v0.4: review, Privasi Saya, konsol Admin & DPO), [`design-system/`](ui/design-system/) (v0.4) | Tim UI/UX |
| [`deploy/`](deploy/) | Stack pilot satu server: Docker Compose (Caddy, engine, worker, PostgreSQL), `gen-secrets.sh`, `smoke.sh` (D-011) | TI / ops |
| [`docs/architecture/`](docs/architecture/) | Batas & kontrak Engine ↔ UI, kebijakan AI, log keputusan | Bersama |
| [`docs/engine/`](docs/engine/) | Riset akurasi, hasil eksperimen, campuran bahasa | Tim engine |
| [`docs/ux/`](docs/ux/) | Kebutuhan UX + PDP, design system | Tim UI/UX |

## Alur kerja development

Repo ini dikelola dengan [aitk](https://github.com/innaka-tech/ai-toolkit) (`aitk.toml`, blok di `AGENTS.md`): mulai dari `aitk brief`, gate `aitk check` (= `scripts/check.sh`: pytest engine + typecheck & unit test UI), selesai lewat `aitk close`. Karakter agen `full` (perubahan terkecil yang berfungsi), gaya bicara `caveman`. Status task dan handoff ada di `docs/ai/`. E2E Playwright dijalankan terpisah (lihat README tiap aplikasi).

## Mulai baca dari

Peta dokumen per pembaca (direksi, DPO, developer, infra): [`docs/README.md`](docs/README.md).


1. [Log keputusan](docs/architecture/keputusan.md)
2. [Pemisahan Engine & UI/UX](docs/architecture/00-pemisahan-engine-dan-uiux.md)
3. [Kebijakan minimalisasi AI](docs/architecture/01-kebijakan-minimalisasi-ai.md)
4. [Riset akurasi ASR & identifikasi pembicara](docs/engine/01-riset-akurasi-asr-dan-identifikasi-pembicara.md)
5. [Hasil eksperimen engine](docs/engine/02-hasil-eksperimen.md)
6. [Campuran bahasa Indonesia–Inggris](docs/engine/03-campuran-bahasa-id-en.md)
7. [Kebutuhan UX: patuh PDP & mudah dipakai](docs/ux/01-kebutuhan-ux-pdp.md)
8. [Design system v0.2](docs/ux/02-design-system.md)
