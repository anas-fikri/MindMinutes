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
| D-008 | 30 Nov 2026 | **Login pengguna = SSO/OIDC standar dengan pola BFF.** Engine menukar kode (Authorization Code + PKCE) di sisi server; browser hanya memegang **cookie sesi HttpOnly `__Host-`, SameSite=Strict**. UI & API **satu origin** lewat reverse proxy. Akun SSO hanya bisa masuk bila orangnya sudah ada di direktori (tanpa auto-provisioning). | Token IdP tidak pernah sampai ke browser, jadi tidak bisa dicuri lewat XSS (sesuai rekomendasi IETF *OAuth 2.0 for Browser-Based Apps* dan OWASP). Tidak terkunci ke vendor: IdP apa pun yang patuh OIDC. | `engine/…/api/auth.py`. Token `mmu_` PoC otomatis mati bila OIDC aktif. Produksi wajib reverse proxy satu origin. Logout mengirim `id_token_hint` (ID token disimpan terenkripsi per sesi) agar sesi SSO di IdP ikut berakhir; tanpa itu Keycloak meminta konfirmasi dan sesi SSO bisa tertinggal di perangkat bersama. Diuji dengan Keycloak 26.0.7. |
| D-009 | 30 Nov 2026 | **Masuk/daftar dengan email kantor + batasan domain** sebagai jalur utama; SSO/OIDC (D-008) menjadi opsi tambahan, bukan prasyarat. Domain dicocokkan persis dan dikelola admin. Kepemilikan email dibuktikan dengan kode 6 digit. Kebijakan pendaftaran: terbuka (domain diizinkan) / hanya direktori / ditutup. | Tidak semua perusahaan punya SSO yang siap dipakai. Pembatasan domain tanpa verifikasi email tidak berarti apa-apa, jadi kode wajib. | Sandi scrypt (OWASP), anti-enumerasi, kunci akun 15 menit, reset mencabut semua sesi. Butuh server SMTP perusahaan (O-007). Token PoC `mmu_` kini mati secara default. |
| D-010 | 30 Nov 2026 | **Satu aplikasi web, menu sesuai peran**; konsol Admin & DPO berada di aplikasi yang sama dengan review & Privasi Saya. **Pemisahan tugas:** admin mengelola sistem (pengguna, domain, perangkat, glosarium), DPO mengawasi (permintaan hak subjek data, log audit). Admin tidak bisa membaca audit maupun isi permintaan DSR. | Satu login & satu shell lebih murah dirawat daripada aplikasi ketiga; pemisahan tugas sesuai praktik ISO 27001 (A.5.3). | Peran disimpan di engine (`person_roles`), ditegakkan per endpoint. Bootstrap admin/DPO pertama lewat CLI. |

## Keputusan yang masih terbuka

| ID | Pertanyaan | Opsi | Butuh dari |
|---|---|---|---|
| O-001 | Anggaran perangkat mic ruang rapat (sekali beli) vs pakai perangkat yang ada | (a) speakerphone/mic array per ruangan, (b) laptop/tablet yang ada + audio quality coach | Pemilik produk. D-001 hanya mengatur biaya *berulang*. |
| O-002 | Efek penarikan persetujuan rekaman terhadap rapat lampau | (a) hentikan pemrosesan ke depan saja, (b) + hapus audio rapat lampau yang masih tersimpan, (c) + redaksi ucapan di transkrip | Legal/DPO |
| O-003 | Nilai retensi default | Audio 30 hari, transkrip ikut kebijakan arsip, voiceprint 12 bulan tidak aktif | Legal/DPO |
| O-004 | Penunjukan DPO (Ps. 53) | — | Legal |
| O-005 | IdP yang dipakai | (a) IdP perusahaan yang sudah ada (Entra ID / Google Workspace / LDAP via Keycloak), (b) Keycloak self-hosted baru. Engine mendukung keduanya tanpa perubahan kode. | TI |
| O-007 | Server email untuk kode verifikasi | (a) SMTP server email perusahaan yang sudah ada (tanpa biaya berulang), (b) relay internal (mis. Postfix). Engine hanya butuh host/port/kredensial SMTP. | TI |
| O-008 | Siapa memegang peran admin & DPO | Minimal 2 admin (cadangan) dan DPO yang bukan admin. Terkait O-004. | Pemilik produk + Legal |
| O-006 | Ekspor data subjek: vektor sidik suara | Saat ini **tidak** disertakan (metadata saja, alasan keamanan P3). Pemohon tetap bisa menghapusnya kapan saja. Perlu konfirmasi bahwa ini memenuhi Ps. 7/13. | Legal/DPO |

**Implementasi sementara O-002:** penarikan persetujuan rekaman berlaku ke depan (status kembali "pending", ditanya ulang per rapat). Penghapusan/redaksi rapat lampau lewat permintaan DPO di "Privasi Saya" (tenggat 3×24 jam), bukan otomatis.
