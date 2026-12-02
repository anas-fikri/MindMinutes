# MindMinutes

Notulen rapat yang jujur, tenang, dan terkendali.

MindMinutes merekam rapat di ruang rapat, mentranskrip **di server internal**, dan menyusun notulen terstruktur (keputusan & tugas) dari **tombol Tandai + aturan + konfirmasi manusia**. Design system ini melayani dua aplikasi React: **perekam ruang rapat** (PWA kiosk) dan **aplikasi web** (review notulen, Privasi Saya, serta konsol Admin & DPO dengan menu sesuai peran, D-010). Versi **v0.4**.

Keputusan produk yang membentuk sistem ini:
- **D-003** rekam hanya dengan persetujuan semua peserta
- **D-004** React
- **D-005** ruang rapat dulu
- **D-006** minim AI: AI generatif lokal opsional, default OFF
- **D-007** campuran Bahasa Indonesia–Inggris
- **D-009** masuk/daftar dengan email kantor + batasan domain
- **D-010** satu aplikasi web, menu sesuai peran, pemisahan tugas admin ↔ DPO

## Arah visual v0.4: "dokumen kerja"

Notulen adalah dokumen, jadi aplikasinya ditata seperti dokumen kerja, bukan template dashboard.

- Halaman putih. Bagian dipisah **garis tipis**, bukan kartu. Kartu hanya untuk butir yang bisa ditindak satu per satu (kandidat keputusan/tugas), datar tanpa bayangan.
- Hierarki dari **tipografi**: judul 24/600, judul bagian 16/600, meta 13. Tidak ada ikon hiasan di judul, tidak ada paragraf pengantar di bawah H1.
- Status = **teks + titik kecil** (`mm-status`). Isian berwarna (pil) hanya untuk yang butuh tindakan: tenggat terlambat/dekat, mode demo, rapat rahasia, sedang merekam.
- Angka, timestamp, kode: **IBM Plex Mono**. Angka ringkasan tampil sebaris (`mm-stats`), bukan kotak KPI.
- Ikon hanya bila membawa makna (sumber identitas pembicara, tombol Tandai di tablet, tombol ikon). Dialog tanpa ikon dalam lingkaran; nada privasi/hapus ditulis sebagai satu baris di atas judul (`mm-dialog__kicker`).
- Baris meta (`Meta`): "/" visual yang disembunyikan dari pembaca layar + koma `sr-only`, bukan "·" di dalam teks terjemahan.

Pemeriksaan: `aitk slop` untuk pola mekanis; review manual memakai daftar di atas (lihat `docs/ux/02-design-system.md` §4.25).

## Prinsip

1. **Status privasi selalu terlihat.** Rekam, biometrik, retensi, dan penggunaan AI punya warna & ikon yang **dikunci** untuk makna itu saja.
2. **Ketidakpastian adalah komponen kelas satu.** "Tidak dikenal", keyakinan sedang, dan kata ragu adalah state resmi, bukan error.
3. **Saran ≠ fakta.** Semua keluaran aturan bergaya *saran* (garis putus-putus, kata "Saran:") **beserta alasannya**, sampai dikonfirmasi manusia.
4. **Manusia menandai, mesin merapikan.** Tombol Tandai saat rapat adalah sumber utama keputusan & tugas.
5. **Tenang, bukan mengawasi.** Tidak ada skor partisipasi, leaderboard, atau nama penolak di layar bersama.
6. **Tidak bergantung warna saja.** Setiap state punya teks; warna dan ikon hanya penguat.

## Suara & microcopy

Bahasa Indonesia baku yang ramah, kalimat pendek, kata kerja di depan. Istilah Inggris kantor ditampilkan apa adanya di transkrip ("deadline", "follow up"). Microcopy UI tetap Indonesia.

| Situasi | ✅ Tulis | ❌ Hindari |
|---|---|---|
| Persetujuan rekam | "Rekam rapat untuk notulen? … Menolak tidak berdampak apa pun pada Anda." | "Dengan melanjutkan, Anda menyetujui…" |
| Ada yang tidak setuju | "Tidak semua peserta setuju direkam. Lanjutkan dengan Catatan Manual?" | "Rapat tidak bisa direkam karena Budi menolak." |
| Pembicara belum pasti | "Pembicara 3 (tidak dikenal) [Beri nama]" | "Speaker unknown" / menebak nama |
| Kandidat dari aturan | "Saran tugas. PIC: Rina (pembicara), dari ‘nanti saya kirim … Jumat’" | "AI menemukan tugas" |
| Retensi | "Audio dihapus otomatis dalam 27 hari" | "Disimpan selama diperlukan" |
| Badge AI | "Transkripsi lokal, tanpa AI generatif" | "Didukung AI canggih" |

Angka & waktu memakai IBM Plex Mono atau `tabular-nums`. Tanggal ditulis "Jum, 4 Des 2026". Contoh nama & data di halaman ini fiktif.

## Warna

Dasar netral (`bg`, `surface`, `text`, `text-2`) dengan satu aksen kerja `brand` (tinta gelap; terang di tema gelap) untuk aksi utama dan fokus. Teks di atas isian solid memakai `on-accent`. Teks di atas warna pembicara memakai `on-speaker`.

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

**IBM Plex Sans** untuk teks dan **IBM Plex Mono** untuk timestamp, angka, kode (keduanya SIL OFL, di-*self-host* lewat `@fontsource`, tanpa CDN pihak ketiga). Bobot yang dimuat: Sans 400/500/600, Mono 400/500.

| Style | Pakai untuk |
|---|---|
| `title-2xl` / `title-xl` / `title-lg` | Judul MoM terbit / halaman / seksi |
| `recorder-timer`, `recorder-button` | Perekam ruang rapat, terbaca dari 2 m |
| `transcript` (17/28) | Membaca transkrip panjang |
| `body`, `label`, `meta` (≥13px) | UI umum, chip, timestamp & alasan kandidat |

## Spasi & bentuk

Skala 4px: `space-1` … `space-10`. Radius kecil: `radius-sm` 4px (chip), `radius-md` 6px (kartu, tombol), `radius-lg` 8px (dialog, tombol Tandai), `radius-full` (avatar, titik). Permukaan datar: `shadow-1` = none; `shadow-2..3` hanya untuk menu dan dialog. Target sentuh ≥`target-min` (44px). Tombol Tandai ≥`target-mark` (96px).

## Ikon

Garis 2px bergaya Lucide (`lucide-react`, ISC). Dipakai hanya bila membawa makna; tidak sebagai hiasan judul, badge, atau tombol berlabel teks. Maknanya tetap:

| Ikon | Makna |
|---|---|
| audio-waveform | Dikenali dari sidik suara |
| user-check | Dikonfirmasi manual |
| at-sign | Saran dari sebutan nama |
| circle-help | Tidak dikenal |
| gavel · list-checks · star | Tandai Keputusan · Tugas · Penting |
| sparkles | **Hanya** teks AI generatif lokal |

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
