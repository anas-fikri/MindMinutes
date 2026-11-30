# Log Keputusan (Decision Log)

Setiap keputusan arsitektur/produk dicatat di sini. Dokumen lain merujuk ID keputusan (mis. `D-004`).

| ID | Tanggal | Keputusan | Alasan singkat | Dampak utama |
|---|---|---|---|---|
| D-001 | 30 Nov 2026 | **Tanpa biaya berulang**: hanya biaya server. Semua komponen self-hosted & open-source dengan lisensi yang boleh dipakai bisnis. | Kendali biaya & data | Tidak ada API ASR/LLM berbayar, tidak ada bot rapat berbayar. DiariZen (CC BY-NC) dikeluarkan. |
| D-002 | 30 Nov 2026 | **Engine dan UI/UX dipisah** lewat kontrak API v1. Kepatuhan PDP ditegakkan di Engine. | Bisa diganti/diaudit terpisah, UI bukan batas keamanan | `docs/architecture/00-…` |
| D-003 | 30 Nov 2026 | **Dasar hukum perekaman = persetujuan (consent)** dari **semua** peserta yang hadir, termasuk tamu. Voiceprint = persetujuan terpisah & opsional. | Pilihan pemilik produk. Paling transparan untuk data spesifik/biometrik. | Alur *consent check-in* sebelum rekam. Bila ada yang tidak setuju → **mode Catatan Manual** (tanpa audio). |
| D-004 | 30 Nov 2026 | **UI memakai React** (TypeScript). | Ekosistem komponen headless & aksesibilitas | `ui/`, design system memakai Radix UI + Lucide + CSS variables |
| D-005 | 30 Nov 2026 | **Ruang rapat dulu**, rapat online fase berikutnya. | Prioritas pemakaian | Perekam tablet/laptop di ruangan, enrollment voiceprint lebih penting, tidak ada metadata platform |
| D-006 | 30 Nov 2026 | **Minimalkan AI.** Logika deterministik dulu. AI hanya bila tidak ada alternatif, dan **wajib berjalan lokal** (on-prem, offline). AI generatif (LLM) **nonaktif secara default** dan hanya menerima potongan minimum. | Tidak semua isi rapat boleh "dibaca" AI. Minimisasi data. | `docs/architecture/01-kebijakan-minimalisasi-ai.md`. Ringkasan MoM berbasis template + aturan, bukan LLM. |
| D-007 | 30 Nov 2026 | **Rapat bisa campuran Bahasa Indonesia–Inggris** (code-switching) dan harus didukung. | Kenyataan rapat kantor | Glosarium dwibahasa, aturan deteksi dwibahasa, konfigurasi bahasa ASR. Lihat `docs/engine/03-campuran-bahasa-id-en.md`. |

## Keputusan yang masih terbuka

| ID | Pertanyaan | Opsi | Butuh dari |
|---|---|---|---|
| O-001 | Anggaran perangkat mic ruang rapat (sekali beli) vs pakai perangkat yang ada | (a) speakerphone/mic array per ruangan, (b) laptop/tablet yang ada + audio quality coach | Pemilik produk. D-001 hanya mengatur biaya *berulang*. |
| O-002 | Efek penarikan persetujuan rekaman terhadap rapat lampau | (a) hentikan pemrosesan ke depan saja, (b) + hapus audio rapat lampau yang masih tersimpan, (c) + redaksi ucapan di transkrip | Legal/DPO |
| O-003 | Nilai retensi default | Audio 30 hari, transkrip ikut kebijakan arsip, voiceprint 12 bulan tidak aktif | Legal/DPO |
| O-004 | Penunjukan DPO (Ps. 53) | — | Legal |
