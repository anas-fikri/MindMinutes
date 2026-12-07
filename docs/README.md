# Peta dokumen MindMinutes

Satu sumber, tiga keluaran: **deck direksi** dibangun dari `docs/bisnis/` + `docs/kepatuhan/`; **dokumentasi developer** dan **dokumentasi infra** adalah berkas di repo ini.

## Direksi & pemilik produk

| Dokumen | Isi |
|---|---|
| [Ringkasan eksekutif](bisnis/01-ringkasan-eksekutif.md) | masalah, solusi, status fitur, alasan layak, batasan |
| [Biaya & TCO](bisnis/02-biaya-tco.md) | biaya MindMinutes vs layanan berbayar, TCO 3 tahun, sumber harga |
| [Rencana pilot](bisnis/03-rencana-pilot.md) | cakupan 6 minggu, prasyarat, KPI, kriteria lanjut/berhenti |
| [Keputusan direksi](bisnis/04-keputusan-direksi.md) | 7 keputusan yang diminta + rekomendasi |

## DPO & Legal

| Dokumen | Isi |
|---|---|
| [DPIA (draf)](kepatuhan/01-dpia.md) | penilaian dampak UU PDP Ps. 34: data, alur, risiko, kontrol, tindakan organisasi |
| [Kebutuhan UX & PDP](ux/01-kebutuhan-ux-pdp.md) | pemetaan pasal UU PDP → fitur |
| [Kebijakan minimalisasi AI](architecture/01-kebijakan-minimalisasi-ai.md) | AI apa yang dipakai, di mana, kenapa LLM nonaktif |
| [Log keputusan](architecture/keputusan.md) | D-001…D-013, pertanyaan terbuka O-xxx |

## Developer

| Dokumen | Isi |
|---|---|
| [README utama](../README.md) | gambaran, struktur repo, alur kerja aitk |
| [Pemisahan Engine & UI](architecture/00-pemisahan-engine-dan-uiux.md) | batas tanggung jawab, kontrak API v1 |
| [Engine](../engine/README.md) | menjalankan lokal, API, CLI admin, konfigurasi, tes |
| [Aplikasi web](../ui/review-web/README.md) · [Perekam](../ui/room-recorder/README.md) · [Design system](../ui/design-system/README.md) | menjalankan, tes unit/e2e, struktur |
| [Design system (spesifikasi)](ux/02-design-system.md) | token, komponen, aturan anti-slop |
| [Riset akurasi](engine/01-riset-akurasi-asr-dan-identifikasi-pembicara.md) · [Hasil eksperimen](engine/02-hasil-eksperimen.md) · [Campuran bahasa](engine/03-campuran-bahasa-id-en.md) | dasar pilihan model dan ambang |
| `ai/` | task, handoff, knowledge (aitk). Mulai dengan `aitk brief` |

## Infra / operasional

| Dokumen | Isi |
|---|---|
| [Menyiapkan CT Proxmox](../deploy/PROXMOX-LXC.md) | spesifikasi, pembuatan CT, Docker, firewall, DNS, root CA perangkat, `.env` kantor, verifikasi |
| [Deploy](../deploy/README.md) | pasang pertama, layanan, backup/restore, monitoring, alert |
| [Runbook](../deploy/RUNBOOK.md) | tindakan per alert dan insiden, restore, rotasi |
