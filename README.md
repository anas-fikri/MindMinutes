# MindMinutes

Aplikasi *minutes of meeting* untuk rapat berbahasa Indonesia: transkripsi, identifikasi pembicara, dan notulen otomatis (ringkasan, keputusan, action item). Didesain **privacy-by-design** (UU PDP No. 27/2022) dan **self-hosted tanpa biaya berulang** (hanya biaya server).

> Status: riset & desain (belum ada kode produksi).

## Struktur repo: Engine dan UI/UX dipisah

| Folder | Isi | Pemilik |
|---|---|---|
| [`engine/`](engine/) | Layanan headless: ASR, diarization, identifikasi pembicara, LLM, policy/consent, API. Saat ini berisi eksperimen akurasi. | Tim engine |
| [`ui/`](ui/) | Semua client: web review/publish, perekam, konsol admin/DPO | Tim UI/UX |
| [`docs/architecture/`](docs/architecture/) | Batas & kontrak Engine ↔ UI | Bersama |
| [`docs/engine/`](docs/engine/) | Riset akurasi & hasil eksperimen | Tim engine |
| [`docs/ux/`](docs/ux/) | Kebutuhan UX + PDP, design system | Tim UI/UX |

## Mulai baca dari

1. [Pemisahan Engine & UI/UX](docs/architecture/00-pemisahan-engine-dan-uiux.md)
2. [Riset akurasi ASR & identifikasi pembicara](docs/engine/01-riset-akurasi-asr-dan-identifikasi-pembicara.md)
3. [Hasil eksperimen engine](docs/engine/02-hasil-eksperimen.md)
4. [Kebutuhan UX: patuh PDP & mudah dipakai](docs/ux/01-kebutuhan-ux-pdp.md)
5. [Design system v0.1](docs/ux/02-design-system.md)
