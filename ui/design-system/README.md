# MindMinutes

Notulen rapat yang jujur, tenang, dan terkendali.

MindMinutes merekam rapat di ruang rapat, mentranskrip **di server internal**, dan menyusun notulen terstruktur (keputusan & tugas) dari **tombol Tandai + aturan + konfirmasi manusia**. Design system ini melayani dua aplikasi React: **perekam ruang rapat** (PWA kiosk) dan **aplikasi web** (review notulen, Privasi Saya, serta konsol Admin & DPO dengan menu sesuai peran, D-010). Versi **v0.3**.

Keputusan produk yang membentuk sistem ini:
- **D-003** rekam hanya dengan persetujuan semua peserta
- **D-004** React
- **D-005** ruang rapat dulu
- **D-006** minim AI: AI generatif lokal opsional, default OFF
- **D-007** campuran Bahasa Indonesia–Inggris
- **D-009** masuk/daftar dengan email kantor + batasan domain
- **D-010** satu aplikasi web, menu sesuai peran, pemisahan tugas admin ↔ DPO

## Prinsip

1. **Status privasi selalu terlihat.** Rekam, biometrik, retensi, dan penggunaan AI punya warna & ikon yang **dikunci** untuk makna itu saja.
2. **Ketidakpastian adalah komponen kelas satu.** "Tidak dikenal", keyakinan sedang, dan kata ragu adalah state resmi, bukan error.
3. **Saran ≠ fakta.** Semua keluaran aturan bergaya *saran* (garis putus-putus, kata "Saran:") **beserta alasannya**, sampai dikonfirmasi manusia.
4. **Manusia menandai, mesin merapikan.** Tombol Tandai saat rapat adalah sumber utama keputusan & tugas.
5. **Tenang, bukan mengawasi.** Tidak ada skor partisipasi, leaderboard, atau nama penolak di layar bersama.
6. **Tidak bergantung warna saja.** Setiap state punya ikon + teks.

## Suara & microcopy

Bahasa Indonesia baku yang ramah, kalimat pendek, kata kerja di depan. Istilah Inggris kantor ditampilkan apa adanya di transkrip ("deadline", "follow up"). Microcopy UI tetap Indonesia.

| Situasi | ✅ Tulis | ❌ Hindari |
|---|---|---|
| Persetujuan rekam | "Rekam rapat untuk notulen? … Menolak tidak berdampak apa pun pada Anda." | "Dengan melanjutkan, Anda menyetujui…" |
| Ada yang tidak setuju | "Tidak semua peserta setuju direkam. Lanjutkan dengan Catatan Manual?" | "Rapat tidak bisa direkam karena Budi menolak." |
| Pembicara belum pasti | "Tidak dikenal · Pembicara 3 [Beri nama]" | "Speaker unknown" / menebak nama |
| Kandidat dari aturan | "Saran tugas · PIC: Rina (pembicara) · dari ‘nanti saya kirim … Jumat’" | "AI menemukan tugas" |
| Retensi | "Audio dihapus otomatis dalam 27 hari" | "Disimpan selama diperlukan" |
| Badge AI | "Transkripsi lokal · Tanpa AI generatif" | "Didukung AI canggih" |

Angka & waktu memakai `tabular-nums`. Tanggal ditulis "Jum, 4 Des 2026". Contoh nama & data di halaman ini fiktif.

## Warna

Dasar netral (`bg`, `surface`, `text`, `text-2`) dengan satu aksen kerja `brand` (teal tenang) untuk aksi utama. Teks di atas isian solid memakai `on-accent`. Teks di atas warna pembicara memakai `on-speaker`.

**Token domain yang dikunci.** Jangan dipakai untuk makna lain. Review desain wajib menolaknya.

| Token | Satu-satunya makna |
|---|---|
| `recording` / `recording-tint` | Sedang merekam |
| `privacy` / `privacy-tint` | Biometrik, persetujuan, hak subjek data |
| `unknown` / `unknown-tint` | Pembicara tidak dikenal / belum pasti (selalu garis putus-putus) |
| `ai` / `ai-tint` | Teks buatan AI generatif lokal (opsional). **Bukan** keluaran aturan. |

**Semantik umum:** `success` (setuju/selesai), `warning` (perlu cek, jeda), `danger` (error, hapus permanen), `info`.

**Palet pembicara** `spk-0` … `spk-11`: hanya untuk identitas pasti (sidik suara/manual), selalu bersama inisial + nama.

Semua pasangan teks sudah dihitung: ≥4.5:1 di `bg`, `surface`, dan setiap `*-tint`, di tema terang maupun gelap. `border-strong` ≥3:1 untuk batas kontrol.

## Tipografi

**Plus Jakarta Sans** (SIL OFL, dirancang di Jakarta, di-*self-host* di produksi) untuk semua teks.

| Style | Pakai untuk |
|---|---|
| `title-2xl` / `title-xl` / `title-lg` | Judul MoM terbit / halaman / seksi |
| `recorder-timer`, `recorder-button` | Perekam ruang rapat, terbaca dari 2 m |
| `transcript` (17/28) | Membaca transkrip panjang |
| `body`, `label`, `meta` (≥13px) | UI umum, chip, timestamp & alasan kandidat |

## Spasi & bentuk

Skala 4px: `space-1` … `space-10`. Radius: `radius-sm` (chip), `radius-md` (kartu, tombol), `radius-lg` (dialog, tombol Tandai), `radius-full` (avatar, titik rekam). Elevasi `shadow-1..3`, yang di tema gelap jadi garis tepi. Target sentuh ≥`target-min` (44px). Tombol Tandai ≥`target-mark` (96px).

## Ikon

Garis 2px bergaya Lucide (`lucide-react`, ISC). Maknanya tetap:

| Ikon | Makna |
|---|---|
| audio-waveform | Dikenali dari sidik suara |
| user-check | Dikonfirmasi manual |
| at-sign | Saran dari sebutan nama |
| circle-help | Tidak dikenal |
| gavel · list-checks · star | Tandai Keputusan · Tugas · Penting |
| shield | Persetujuan / privasi |
| server | Diproses di server internal |
| timer | Retensi / auto-hapus |
| sparkles | **Hanya** teks AI generatif lokal |
| messages-square | Bicara bersamaan (overlap) |

## Komponen

- **Rekam:** RecordingIndicator, ConsentCheckIn, MarkButtons, RoomRecorder
- **Transkrip:** SpeakerChip, TranscriptSegment
- **Review & MoM:** CandidateCard, ReviewQueue, PublishGate
- **Privasi:** ConsentGate, StatusBadges

Tipe props React ada di `components/index.d.ts`. Gaya ada di `components/bundle.css` (semua nilai dari token, tanpa hex).

## Pola

| Pola | Aturan |
|---|---|
| Consent before capture | Tidak ada state "merekam" tanpa check-in lengkap. Fallback selalu ada: Catatan Manual. |
| Equal-weight choice | "Setuju" dan "Tidak setuju" bergaya sama. Esc = opsi paling privat. |
| Mark, don't guess | Kandidat dari tombol Tandai tampil di atas. Kandidat aturan saja tampil sebagai saran. |
| Explain why | Setiap kandidat menampilkan pola yang cocok |
| Trace to source | Setiap butir MoM bisa diputar dari audionya |
| Honest unknown | "Pembicara n" adalah state normal. Rename sekali berlaku untuk semua ucapan. |
| AI provenance | `ai` + sparkles + "AI lokal" hanya untuk teks AI generatif, berstatus draf |
| Undo over confirm | Undo 10 detik untuk edit. Konfirmasi ketik "HAPUS" hanya untuk hapus permanen. |

## Aksesibilitas

Target WCAG 2.2 AA:
- Fokus terlihat (2px `brand`).
- Review sepenuhnya bisa dengan keyboard (J/K/Enter/E/Space).
- `role="status"` untuk indikator rekam.
- Denyut berhenti saat `prefers-reduced-motion`.
- Zoom 200% tanpa scroll horizontal.

## Stack (semua gratis)

- React + TypeScript + Vite
- Radix UI Primitives
- lucide-react
- CSS variables dari `tokens.json` + CSS Modules
- Storybook
- axe-core + Playwright
- react-i18next
