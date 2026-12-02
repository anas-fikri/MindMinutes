# MindMinutes Design System v0.4 — "Jujur, Tenang, Terkendali"

> Mode: `/design-system extend`. Repo masih greenfield, jadi belum ada yang bisa diaudit, dan sistem ini didesain dari nol.
> Kebutuhan sumbernya ada di `01-kebutuhan-ux-pdp.md`. Semua aset **bebas biaya & lisensi terbuka** (D-001).
> Keputusan yang berlaku: **D-003** rekam berbasis persetujuan, **D-004 React**, **D-005 ruang rapat dulu**, **D-006 minim AI**, **D-007 campuran bahasa**, **D-009** masuk dengan email + batasan domain, **D-010** satu aplikasi web dengan menu sesuai peran.
> **v0.3** (`/design-system extend`): Field & Banner, EmailAuthForm, DomainPolicy, RoleNav/SubNav, DSRQueue + SlaBadge, AuditLogTable, OneTimeSecret, DestructiveConfirm (§4.17–4.24), token `danger-tint`/`info-tint`, dan dua perbaikan audit (lihat §8).
> **v0.4** (redesign anti-slop, AITK `standards anti-slop`): arah visual "dokumen kerja" (§4.25): permukaan datar dipisah garis, IBM Plex Sans + Plex Mono, aksen `brand` tinta gelap menggantikan teal, radius kecil, status teks + titik, dialog tanpa ikon lingkaran.
> **Sumber implementasi:** `ui/design-system/` (tokens.json, bundle.css, tipe React `components/index.d.ts`, panduan & preview tiap komponen). Halaman preview interaktif (privat, bagikan lewat menu Share): https://claude.ai/artifact/EQU71PrVB53ppsWRPzGPuv

## 1. Prinsip sistem

1. **Status privasi selalu terlihat, tidak pernah mengejutkan.** Rekam, biometrik, dan retensi punya token warna dan ikon yang **dikunci** untuk makna itu saja.
2. **Ketidakpastian adalah komponen kelas satu.** Confidence, sumber identitas, dan "tidak dikenal" punya varian visual resmi, bukan improvisasi tiap layar.
3. **Saran ≠ fakta.** Semua keluaran otomatis (aturan) yang belum dikonfirmasi memakai gaya *saran* yang sama, **beserta alasannya**. Keluaran AI generatif lokal (opsional) memakai penanda AI tersendiri yang tidak bisa disamarkan.
4. **Tidak bergantung warna saja.** Setiap state punya teks (WCAG 1.4.1); warna dan ikon hanya penguat.
5. **Konsistensi > kreativitas.** Layar baru wajib menyusun dari komponen yang ada. Pola baru masuk lewat proses `extend`.

## 2. Fondasi bebas biaya

| Aset | Pilihan | Lisensi | Biaya |
|---|---|---|---|
| Font UI | **IBM Plex Sans** (v0.4; sebelumnya Plus Jakarta Sans) | SIL OFL 1.1 | Gratis, *self-host* lewat `@fontsource` (tanpa CDN pihak ketiga) |
| Font angka/timestamp/kode | **IBM Plex Mono** | SIL OFL 1.1 | Gratis, *self-host* |
| Ikon | **Lucide** | ISC | Gratis |
| Framework (D-004) | **React + TypeScript**, build dengan Vite | MIT | Gratis |
| Primitive aksesibel | **Radix UI Primitives** (Dialog, DropdownMenu, Tooltip, Toggle, Tabs, Toast) | MIT | Gratis |
| Ikon | **lucide-react** | ISC | Gratis |
| Styling | CSS custom properties (token) + CSS Modules | — | Gratis |
| Dokumentasi komponen | Storybook (self-host statis) | MIT | Gratis |
| Uji aksesibilitas | axe-core + Playwright | MPL-2.0 / Apache-2.0 | Gratis |
| Teks UI | react-i18next (Bahasa Indonesia default, Inggris menyusul) | MIT | Gratis |
| Perekam ruang rapat | React **PWA** (Web Audio + MediaRecorder, buffer IndexedDB saat jaringan putus), mode kiosk di tablet/laptop | — | Gratis |
| Desain | Penpot (self-host) atau Figma free | MPL / freemium | Opsional |

## 3. Design tokens

### 3.1 Warna

Semua pasangan di bawah sudah **dihitung** contrast ratio-nya (rumus WCAG 2.x). Nilai = rasio vs `bg` / vs `surface`. Target AA teks normal ≥4.5:1.

**Netral & brand**

| Token | Light | Rasio | Dark | Rasio |
|---|---|---|---|---|
| `--mm-bg` | `#FFFFFF` | — | `#0F1218` | — |
| `--mm-surface` | `#F5F6F8` | — | `#161A22` | — |
| `--mm-border` | `#E3E6EB` | (dekoratif) | `#2A303B` | (dekoratif) |
| `--mm-text` | `#14171F` | 17.9 / 16.7 | `#ECEEF2` | 16.1 / 14.9 |
| `--mm-text-2` | `#4A5160` | 8.0 / 7.4 | `#A9B0BD` | 8.6 / 7.9 |
| `--mm-brand` | `#1C2533` (tinta, v0.4) | 15.4 / 14.3 | `#DDE3EC` | 14.5 / 13.5 |

**Semantik umum**

| Token | Light | Rasio | Dark | Rasio |
|---|---|---|---|---|
| `--mm-success` | `#067647` | 5.7 / 5.3 | `#47CD89` | 9.3 / 8.5 |
| `--mm-warning` | `#9A4A07` | 6.3 / 5.8 | `#F7B04A` | 10.1 / 9.3 |
| `--mm-danger` | `#B42318` | 6.6 / 6.1 | `#F97066` | 6.7 / 6.2 |
| `--mm-info` | `#175CD3` | 6.0 / 5.6 | `#6AA8FF` | 7.7 / 7.1 |
| `--mm-danger-tint` (v0.3) | `#FEF0EF` | latar; `danger` di atasnya 5.9 | `#3A1715` | `danger` 5.7 |
| `--mm-info-tint` (v0.3) | `#E8F0FD` | latar; `info` di atasnya 5.2 | `#122641` | `info` 6.3 |

> **v0.3 (temuan audit):** pesan galat sebelumnya memakai `recording-tint`, padahal token itu dikunci untuk "sedang merekam". Sekarang galat memakai `danger-tint` (komponen `mm-banner--err`).

**Semantik domain (dikunci, tidak boleh dipakai untuk makna lain)**

| Token | Makna tunggal | Light | Rasio | Dark | Rasio |
|---|---|---|---|---|---|
| `--mm-recording` | Sedang merekam | `#C8251A` | 5.6 / 5.2 | `#FF6B5E` | 6.7 / 6.2 |
| `--mm-privacy` | Data biometrik / persetujuan / hak subjek data | `#5B3CC4` | 7.3 / 6.8 | `#A995F7` | 7.4 / 6.8 |
| `--mm-unknown` | Pembicara tidak dikenal / belum pasti | `#5E6573` | 5.9 / 5.5 | `#9AA1AD` | 7.2 / 6.6 |
| `--mm-ai` | Teks yang dihasilkan **AI generatif lokal** (opsional) | `#A3195B` | 7.4 / 6.9 | `#F48FB1` | 8.4 / 7.7 |

Teks putih di atas tombol: brand 6.1, recording 5.6, privacy 7.3 (semua lolos AA).

**Palet pembicara (12 warna kategorikal)** untuk avatar dengan inisial putih. Rasio inisial putih: 5.7–7.9, semua lolos AA.

`#1D4ED8 #B42318 #067647 #7A2E9E #9A4A07 #0F6E66 #B4235F #4338CA #3F6212 #155E75 #6B4E16 #475467`

Token: `--mm-spk-0` … `--mm-spk-11` (urutan sesuai daftar di atas). Aturan: warna pembicara **selalu** didampingi inisial + nama. Pembicara tak dikenal **tidak** mendapat warna palet, tapi memakai `--mm-unknown` dengan border putus-putus.

### 3.2 Tipografi

| Token | Ukuran/line-height | Pakai untuk |
|---|---|---|
| `--mm-font` | "IBM Plex Sans", system-ui, sans-serif | Semua teks |
| `--mm-font-mono` | "IBM Plex Mono", ui-monospace, monospace | Timestamp, angka ringkasan, timer, kode, token |
| `--mm-text-xs` | 12/16 | Metadata, timestamp |
| `--mm-text-sm` | 14/20 | Label, chip, tabel |
| `--mm-text-md` | 16/24 | Body UI |
| `--mm-text-transcript` | 17/28 | Baca transkrip panjang (keterbacaan) |
| `--mm-text-lg` | 20/28 | Judul seksi |
| `--mm-text-xl` | 24/32 | Judul halaman |
| `--mm-text-2xl` | 30/38 | Judul MoM terbit |

Bobot: 400 body, 500 label, 600 judul (700 tidak dimuat). Angka dan timestamp: Plex Mono atau `tabular-nums`.

### 3.3 Spasi, radius, elevasi, motion

| Kategori | Token |
|---|---|
| Spasi (basis 4) | `--mm-space-1..10` = 4, 8, 12, 16, 20, 24, 32, 40, 48, 64 px |
| Radius | `--mm-radius-sm` 4px (chip), `--mm-radius-md` 6px (kartu, input), `--mm-radius-lg` 8px (dialog), `--mm-radius-full` (avatar, indikator) |
| Elevasi | `--mm-shadow-1` = none (v0.4: kartu datar), `--mm-shadow-2` (popover), `--mm-shadow-3` (dialog). Di dark mode diganti border terang. |
| Motion | `--mm-dur-fast` 120ms, `--mm-dur-base` 200ms, `--mm-dur-slow` 320ms, `--mm-ease` cubic-bezier(.2,0,0,1). Pulse rekam 1600ms. |
| Target sentuh | Minimal 44×44 px (mobile recorder) |
| Reduced motion | `prefers-reduced-motion: reduce`: pulse diganti titik statis + teks "Merekam" |

### 3.4 Token sebagai kode

```css
:root {
  --mm-bg:#FFFFFF; --mm-surface:#F5F6F8; --mm-border:#E3E6EB;
  --mm-text:#14171F; --mm-text-2:#4A5160; --mm-brand:#1C2533;
  --mm-success:#067647; --mm-warning:#9A4A07; --mm-danger:#B42318; --mm-info:#175CD3;
  --mm-recording:#C8251A; --mm-privacy:#5B3CC4; --mm-unknown:#5E6573; --mm-ai:#A3195B;
  --mm-font:"IBM Plex Sans", system-ui, sans-serif; --mm-font-mono:"IBM Plex Mono", ui-monospace, monospace;
  --mm-radius-sm:4px; --mm-radius-md:6px; --mm-radius-lg:8px;
  --mm-dur-fast:120ms; --mm-dur-base:200ms; --mm-ease:cubic-bezier(.2,0,0,1);
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --mm-bg:#0F1218; --mm-surface:#161A22; --mm-border:#2A303B;
    --mm-text:#ECEEF2; --mm-text-2:#A9B0BD; --mm-brand:#DDE3EC;
    --mm-success:#47CD89; --mm-warning:#F7B04A; --mm-danger:#F97066; --mm-info:#6AA8FF;
    --mm-recording:#FF6B5E; --mm-privacy:#A995F7; --mm-unknown:#9AA1AD; --mm-ai:#F48FB1;
  }
}
:root[data-theme="dark"] { /* nilai sama dengan blok dark di atas */ }
```

## 4. Komponen

### 4.1 Inventaris

| Komponen | Tipe | Prioritas | Status |
|---|---|---|---|
| Button, IconButton, Input, Select, Checkbox, Toggle, Dialog, Toast, Tabs, Tooltip, Table, Badge, Avatar, Skeleton | Dasar (dari library headless + token) | P0 | Adopsi |
| **RoomRecorder** (layout kiosk tablet/laptop ruangan) | Domain, D-005 | P0 | Baru (4.12) |
| **ConsentCheckIn** (status persetujuan semua peserta + QR + lisan terekam) | Privasi, D-003 | P0 | Baru (4.13) |
| **MarkButtons** (Tandai Keputusan/Tugas/Penting) | Domain, D-006 | P0 | Baru (4.14) |
| **ManualNotesMode** | Domain, D-003 | P0 | Baru (4.13) |
| **CandidateCard** (kandidat dari aturan + alasan) | Domain, D-006 | P0 | Baru (4.15) |
| **AIUsageBadge** | Privasi, D-006 | P0 | Baru (4.16) |
| **RecordingIndicator** | Domain | P0 | Baru (4.2) |
| **ConsentGate / ConsentNotice** | Domain, privasi | P0 | Baru (4.3) |
| **SpeakerChip** | Domain, ketidakpastian | P0 | Baru (4.4) |
| **TranscriptSegment** | Domain | P0 | Baru (4.5) |
| **ReviewQueue** | Pola | P0 | Baru (4.6) |
| **ActionItemCard** + **PublishGate** | Domain | P0 | Baru (4.7) |
| **RetentionBadge**, **ProcessingRegionBadge** | Privasi | P0 | Baru (4.8) |
| **PrivacyCenter** (Privasi Saya), **ConsentReceipt**, **DataRequestForm** | Privasi | P0 | Baru (4.9) |
| **VoiceEnrollment** (wizard + meter kualitas) | Privasi | P1 | **v0.3.1 diimplementasikan** (4.10) |
| **AudioQualityCoach** | Domain | P1 | Baru (4.11) |
| **ParticipantRoster** | Domain | P1 | Baru |
| **DestructiveConfirm** | Pola | P1 | Baru |
| **Field**, **Banner** (`mm-field`, `mm-banner`) | Dasar | P0 | v0.3 (4.17), dipindah dari aplikasi ke sistem |
| **EmailAuthForm** (Masuk / Daftar / Lupa sandi) + **CodeInput** | Akses | P0 | v0.3 (4.18) |
| **DomainPolicy** (TokenList domain + kebijakan pendaftaran) | Admin | P0 | v0.3 (4.19) |
| **RoleNav** + **SubNav** (menu berbasis peran) | Navigasi | P0 | v0.3 (4.20) |
| **DSRQueue** + **SlaBadge** + **SlaSummary** | DPO | P0 | v0.3 (4.21) |
| **AuditLogTable** (di atas **DataTable**) | DPO | P0 | v0.3 (4.22) |
| **OneTimeSecret** (token pairing perangkat) | Admin | P0 | v0.3 (4.23) |
| **DestructiveConfirm** | Pola | P0 | v0.3 (4.24), sebelumnya hanya aturan |
| **IncidentNotice** | DPO | P1 | Belum |

### 4.2 Komponen baru: RecordingIndicator

**Masalah:** peserta harus selalu tahu kapan direkam (transparansi, Ps. 5/16). Indikator yang tidak konsisten menimbulkan rasa diawasi.

| Properti | Tipe | Default | Deskripsi |
|---|---|---|---|
| `state` | `idle`·`armed`·`recording`·`paused`·`processing`·`error` | `idle` | Status rekam |
| `elapsed` | detik | 0 | Durasi |
| `mode` | `normal`·`confidential` | `normal` | Rapat rahasia menampilkan ikon gembok + "Lokal saja" |
| `compact` | bool | false | Versi bar atas vs pill |

| State | Visual | Perilaku |
|---|---|---|
| armed | Titik abu + "Siap merekam" | Menunggu notice dikonfirmasi |
| recording | Titik `--mm-recording` berdenyut + "Merekam 12:04" | Persisten di semua layar perekam, tidak bisa disembunyikan |
| paused | Ikon jeda + "Dijeda" (warna `--mm-warning`) | Audio tidak direkam |
| processing | Spinner + "Memproses…" | Setelah rekam selesai |
| error | Ikon ⚠ + "Rekaman terputus" (`--mm-danger`) | CTA "Lanjutkan" |

**A11y:** `role="status"` + `aria-live="polite"` untuk perubahan state. Pulse mati saat reduced-motion.
**Token:** `--mm-recording`, `--mm-warning`, `--mm-danger`, `--mm-dur-slow`.

### 4.3 Komponen baru: ConsentGate / ConsentNotice

**Masalah:** persetujuan harus eksplisit, terpisah per tujuan, mudah dipahami, dan menolak harus semudah menyetujui (Ps. 20–22, 24).

| Properti | Tipe | Default | Deskripsi |
|---|---|---|---|
| `purpose` | `recording`·`voiceprint`·`local_ai_summary`·`model_training` | — | Satu gate = satu tujuan |
| `summary` | teks | — | 1–2 kalimat, bahasa awam |
| `details` | sections | — | Tujuan, data, retensi, siapa yang akses, hak Anda, kontak DPO |
| `noticeVersion` | string | — | Dikirim ke engine sebagai bukti |
| `variant` | `gate` (blocking dialog)·`banner`·`inline` | `gate` | Biometrik **wajib** `gate` |
| `onDecision` | (granted: bool) | — | Kedua pilihan memanggil callback |

| Varian | Dipakai untuk |
|---|---|
| gate | Persetujuan rekaman standing (onboarding), voiceprint, AI lokal per rapat, pelatihan model |
| banner | Pengingat "rekaman dimulai" setelah check-in (non-blocking) |
| inline | Halaman QR persetujuan tamu (tanpa login) |

| State | Perilaku |
|---|---|
| default | Dua tombol bobot setara: **[Setuju …]** **[Tidak sekarang]**. Tidak ada checkbox pra-centang. |
| details-open | Accordion "Detail privasi" terbuka, fokus pindah ke judul detail |
| submitting | Tombol loading, dialog tidak bisa ditutup |
| recorded | Toast "Persetujuan tersimpan · Lihat tanda terima" |

**A11y:** `role="dialog"`, `aria-modal="true"`, fokus awal ke judul, Esc = "Tidak sekarang" (bukan setuju).
**Token:** `--mm-privacy` hanya untuk baris "Data pribadi" di atas judul dan tautan detail privasi (v0.4: tanpa ikon perisai), tombol netral setara.

| ✅ Do | ❌ Don't |
|---|---|
| Satu tujuan per gate | Menggabungkan consent rekam + voiceprint + pelatihan |
| Esc/tutup = menolak | Menutup dialog dianggap setuju |
| Tampilkan retensi konkret ("12 bulan tidak aktif") | "Selama diperlukan" |

### 4.4 Komponen baru: SpeakerChip

**Masalah:** nama pembicara berasal dari sumber dengan tingkat kepastian berbeda. User harus tahu mana yang pasti, mana yang tebakan, dan bisa mengoreksi cepat.

| Properti | Tipe | Default | Deskripsi |
|---|---|---|---|
| `displayName` | string | "Pembicara n" | Nama atau label cluster |
| `source` | `voiceprint`·`name_mention`·`manual`·`unknown` (+`platform` fase online) | `unknown` | Dari kontrak engine `identity_source`. Tidak ada sumber nama dari AI (D-006). |
| `confidence` | 0–1 | — | Ditampilkan sebagai level, bukan angka mentah |
| `colorIndex` | 0–11 | auto | Hanya untuk identitas terkonfirmasi |
| `editable` | bool | true | Rename / "bukan saya" |

| Varian (source) | Visual | Ikon (Lucide) | Teks bantu (tooltip) |
|---|---|---|---|
| voiceprint | Solid, warna pembicara | `audio-waveform` | "Dikenali dari sidik suara · keyakinan tinggi/sedang" |
| manual | Solid, warna pembicara | `user-check` | "Dikonfirmasi oleh {nama}" |
| name_mention | **Outline putus-putus**, teks miring, prefix "Saran:" | `at-sign` | "Disebut namanya sebelum giliran ini ('Pak Budi, silakan') · perlu konfirmasi" |
| unknown | Outline putus-putus `--mm-unknown` | `circle-help` | "Belum dikenali · beri nama" |
| platform *(fase online)* | Solid, warna pembicara | `video` | "Dari akun rapat online" |

Level confidence (hanya untuk `voiceprint`): tinggi = tanpa penanda tambahan. Sedang = titik `--mm-warning` + "perlu cek". Rendah = otomatis jadi `unknown` (keputusan engine, bukan UI).

| State | Perilaku |
|---|---|
| hover/focus | Tooltip sumber + confidence |
| menu | Beri nama / Ganti nama (berlaku untuk **semua** ucapan cluster) · Gabungkan dengan… · Ini bukan saya · Ini saya |
| updating | Skeleton tipis, optimistic update + undo 10 detik |

**A11y:** tombol dengan `aria-haspopup="menu"`. Label terbaca: "Budi S., dikenali dari sidik suara, keyakinan sedang, buka menu".

### 4.5 Komponen baru: TranscriptSegment

| Properti | Tipe | Deskripsi |
|---|---|---|
| `speaker` | SpeakerChip props | — |
| `start`/`end` | detik | Timestamp `tabular-nums`, klik = putar audio |
| `words[]` | {w, conf} | Kata dengan conf < ambang diberi garis bawah titik-titik `--mm-warning` |
| `overlap` | bool | Ikon `messages-square` + "bicara bersamaan" (atribusi kurang pasti) |
| `needsReview` | bool | Garis kiri `--mm-warning` |
| `editable` | bool | Edit inline, Enter simpan, Esc batal |

### 4.6 Pola baru: ReviewQueue

**Masalah:** user tidak punya waktu membaca ulang seluruh transkrip, padahal akurasi tidak 100%.

| Urutan | Kategori item | Aksi cepat |
|---|---|---|
| 1 | Action item tanpa PIC / PIC saran AI | Pilih PIC dari peserta |
| 2 | Pembicara tidak dikenal | Beri nama sekali → semua ucapan |
| 3 | Nama keyakinan sedang / saran dari sebutan nama | Konfirmasi / Bukan |
| 4 | Angka, tanggal, nama entitas confidence rendah | Edit inline sambil dengar audio |

Keyboard: `J/K` item berikut/sebelum, `Enter` konfirmasi, `E` edit, `Space` putar audio 5 detik di sekitar item. Progres "3 dari 7 selesai". Queue kosong = tombol Publish aktif.

### 4.7 Komponen baru: ActionItemCard + PublishGate

ActionItemCard: teks tugas, PIC (`owner_status`: `suggested` dengan gaya saran / `confirmed` solid), tenggat, tautan "Lihat kutipan" (loncat ke segmen sumber), status.

PublishGate (checklist sebelum terbit):
- [ ] Semua action item punya PIC terkonfirmasi
- [ ] Tidak ada pembicara "tidak dikenal" yang menyampaikan keputusan/tugas
- [ ] Daftar penerima MoM = peserta (+ tambahan eksplisit)
- [ ] Badge retensi dibaca

Tombol "Terbitkan" baru aktif setelah item wajib terpenuhi. Yang menerbitkan dicatat di audit.

### 4.8 RetentionBadge & ProcessingRegionBadge

- RetentionBadge: ikon `timer` + "Audio dihapus otomatis dalam 27 hari". Varian `confidential`: "Audio dihapus saat notulen terbit".
- ProcessingRegionBadge: ikon `server` + "Diproses di server internal". Wajib berubah jadi peringatan `--mm-warning` bila suatu saat ada adapter eksternal.

### 4.9 PrivacyCenter (Privasi Saya)

Bagian-bagian berurutan, dipisah garis, judul di kolom kiri (v0.4; sebelumnya kartu beraksen `--mm-privacy`):

1. **Sidik suara**: status (Aktif sejak … / Tidak aktif), [Rekam ulang] [Jeda] [Hapus permanen]
2. **Persetujuan saya**: daftar per tujuan + tanda terima (unduh)
3. **Rapat tempat saya teridentifikasi**: daftar + aksi "Ini bukan saya"
4. **Unduh data saya**: JSON + DOCX
5. **Permintaan lain**: formulir (koreksi/hapus/batasi/keberatan) + status & tenggat SLA
6. **Riwayat akses data saya**: siapa membuka atribusi saya, kapan

### 4.10 VoiceEnrollment (wizard) — diimplementasikan v0.3.1

Route `#/privasi/sidik-suara` (tombol **Rekam sidik suara** / **Rekam ulang** di kartu Sidik suara, hanya bila server punya model lokal). 5 langkah dengan progres "Langkah n dari 5", fokus pindah ke judul tiap langkah:

1. **Penjelasan**: apa, kenapa, biometrik terenkripsi terpisah, **rekaman dibuang setelah diproses**, hapus otomatis 12 bulan tidak dipakai, tetap bisa rapat tanpa sidik suara.
2. **Persetujuan** (ConsentGate lapis 2: tujuan, data, penyimpanan, masa simpan, akses, hak) + versi pemberitahuan. **Equal-weight choice**: "Tidak sekarang" dan "Setuju & lanjut" berbobot visual sama. Persetujuan dikirim bersama rekaman dan dicatat engine **sebelum** audio diproses; versi pemberitahuan yang tidak sama ditolak (409).
3. **Cek mikrofon**: meter level (`role="meter"`) + pesan pelatih (AudioQualityCoach §4.11, logika dari `ui/shared/audio/quality.ts` yang juga dipakai perekam) + **ukur keheningan 3 detik**. Sampel hening ini dipakai engine untuk mendeteksi suara orang lain di sekitar.
4. **Baca teks** (±75 kata, kalimat kantor dengan sisipan Inggris, D-007): rekam maks. 30 dtk, berhenti otomatis; **Selesai** aktif setelah 20 dtk; **Ulangi** membuang rekaman tanpa mengirim.
5. **Hasil**: diterima → "Sidik suara aktif" + jumlah detik ucapan + unduh tanda terima persetujuan; ditolak → alasan spesifik + **Coba lagi** (kembali ke langkah 4, atau ke langkah 3 bila alasannya terkait keheningan/derau).

| Alasan engine | Pesan (ringkas) |
|---|---|
| `too_short` / `too_little_speech` | Baca teks sampai selesai / tanpa jeda panjang |
| `too_quiet` / `clipping` | Dekatkan / jauhkan mikrofon |
| `too_noisy` | Ruangan terlalu bising |
| `background_voices` | Ada suara orang lain di sekitar → ukur keheningan ulang |
| `multiple_voices` | Lebih dari satu suara atau ruangan bergema |
| `similar_to_other` | Rekaman tidak bisa dipakai (tidak menyebut siapa yang mirip) |
| `too_many_attempts` | Maks. 5 percobaan per jam |

Mikrofon memakai constraint yang sama dengan perekam ruang rapat (tanpa echo cancellation/noise suppression/AGC) dan ditutup saat keluar dari wizard. **Tidak ada pengingat**: wizard hanya dibuka atas inisiatif pengguna (lebih ketat dari rencana awal "maks. 1 pengingat per 90 hari").

### 4.11 AudioQualityCoach

Mengonsumsi event `recording.quality` dari engine. Muncul **hanya** saat ada masalah, tidak mengganggu:

| Kondisi dari engine | Pesan |
|---|---|
| Level rendah / jarak jauh | "Suara terdengar jauh. Letakkan perangkat di tengah meja." |
| Bising tinggi | "Bising terdeteksi. Tutup pintu atau matikan AC dekat perangkat." |
| Banyak bicara bersamaan | "Banyak yang bicara bersamaan. Notulen bagian ini bisa kurang akurat." |

### 4.12 Komponen baru: RoomRecorder (D-005)

**Masalah:** perekam dipakai bersama di ruang rapat, dioperasikan notulis sambil ikut rapat. Harus bisa dipakai sekilas dari jarak 1–2 meter.

| Area layar (tablet landscape) | Isi |
|---|---|
| Atas | `RecordingIndicator` besar + timer, nama rapat & ruangan, `AIUsageBadge`, `RetentionBadge` |
| Tengah | Tiga `MarkButtons` (min. 96×96 px), daftar tanda terakhir |
| Bawah | Jeda/Lanjut, Selesai, status jumlah peserta (✓ 6/6), `AudioQualityCoach` (hanya saat ada masalah) |

State: `checkin` → `ready` → `recording` ⇄ `paused` → `uploading` → `done`, ditambah `manual_notes` (tanpa audio, `MarkButtons` tetap ada untuk mencatat poin). Wake-lock layar aktif saat merekam. Rekaman dibuffer lokal terenkripsi (IndexedDB) bila jaringan putus, lalu dikirim ulang otomatis.

### 4.13 Komponen baru: ConsentCheckIn + ManualNotesMode (D-003)

**Masalah:** rekaman berbasis persetujuan semua peserta yang hadir, termasuk tamu, harus selesai dalam ≤1–2 menit tanpa mempermalukan siapa pun.

| Properti | Tipe | Deskripsi |
|---|---|---|
| `participants` | {id, name, kind, present, consent: `granted`·`pending`·`declined`} [] | Dari undangan + tamu tambahan |
| `channels` | `app`·`qr`·`verbal_recorded` | Kanal persetujuan yang tersedia |
| `onStart` | (mode: `recorded`·`manual_notes`) | Mode ditentukan engine dari status persetujuan |

| State | Visual & perilaku |
|---|---|
| collecting | Ringkasan "5 dari 6 setuju · 1 menunggu". QR besar untuk tamu. Tombol "Persetujuan lisan" membuka skrip baca + perekam klip bukti 10 detik. |
| all-granted | Tombol **Mulai rekam** aktif (`--mm-brand`) |
| some-declined | Tombol berubah jadi **Mulai Catatan Manual**. Layar ruangan tidak menampilkan **siapa** yang menolak, detailnya hanya di perangkat notulis. |
| late-joiner | Saat merekam: banner kecil "1 peserta baru", rekaman **otomatis dijeda** sampai statusnya ✓ |

**A11y:** daftar peserta sebagai `<ul>` dengan status teks + ikon (`check`, `clock`, `x`). QR punya alternatif tautan pendek.
**Do/Don't:** jangan pernah mengaktifkan tombol rekam dengan status `pending`. Jangan menampilkan nama penolak di layar bersama.

ManualNotesMode memakai template MoM yang sama (agenda, keputusan, tugas, catatan) dan `MarkButtons` membuat entri teks bertimestamp. Badge "Tanpa rekaman" menggantikan indikator rekam.

### 4.14 Komponen baru: MarkButtons (D-006)

| Varian | Ikon | Efek |
|---|---|---|
| Keputusan | `gavel` | Bookmark `decision` + jendela ±30 detik masuk kandidat keputusan |
| Tugas | `list-checks` | Bookmark `action` + kandidat tugas (PIC/tenggat dicari oleh aturan di sekitar tanda) |
| Penting | `star` | Bookmark `important` |

Interaksi: satu ketuk = tanda + haptic/flash 200ms + toast "Keputusan ditandai · 12:41 [Urungkan] [+ Catatan]". Shortcut keyboard (laptop): `K`, `T`, `P`.

### 4.15 Komponen baru: CandidateCard (D-006)

Kartu kandidat dari rule engine di template MoM. Selalu bergaya *saran* sampai dikonfirmasi.

| Bagian | Isi |
|---|---|
| Teks | Kutipan segmen sumber (bisa diedit menjadi kalimat MoM) |
| Atribut | PIC (sumber: pembicara / disebut namanya), tenggat (dari "paling lambat Jumat" → Jum 4 Des), asal (`Ditandai` / `Aturan`) |
| **Alasan** | "Cocok: ‘nanti saya’ (komitmen) · ‘paling lambat Jumat’ (tenggat) · ditandai 00:12:41" |
| Aksi | [Konfirmasi] [Edit] [Abaikan] · putar audio sumber |

Kandidat dengan asal `Ditandai` tampil di atas dan sudah terbuka. Kandidat `Aturan` saja tampil ringkas.

### 4.16 Komponen baru: AIUsageBadge (D-006)

| Varian | Teks | Ikon | Token |
|---|---|---|---|
| default | Transkripsi lokal · Tanpa AI generatif | `server` | netral |
| local-ai | Transkripsi lokal · Ringkasan AI lokal | `sparkles` | `--mm-ai` |
| manual | Tanpa rekaman · Catatan manual | `notebook-pen` | netral |

Klik membuka penjelasan: model apa yang dipakai, di mana berjalan (server internal, tanpa internet), dan apa yang dibaca (AI lokal: hanya bagian yang ditandai).

### 4.17 Field & Banner (dasar, v0.3)

**Masalah.** Input dan pesan status didefinisikan ulang di tiap aplikasi, dan satu di antaranya memakai token domain yang salah.

| Kelas | Isi | Aturan |
|---|---|---|
| `mm-field` + `__label` / `__hint` / `__error` | Label di atas, petunjuk di bawah, galat menggantikan petunjuk | Galat dihubungkan lewat `aria-describedby`; input diberi `aria-invalid="true"` |
| `mm-input`, `mm-select`, `mm-textarea` | Tinggi minimum `--target-min` (44 px) | Fokus: outline 2 px `--brand` |
| `mm-banner--ok / --warn / --err / --info` | Pesan di dalam halaman | Ikon + teks. `--err` = `danger-tint`, **bukan** `recording-tint` |

### 4.18 Komponen baru: EmailAuthForm + CodeInput (D-009)

**Masalah.** Tidak semua perusahaan punya SSO yang siap dipakai. Pengguna perlu bisa daftar dan masuk dengan email kantor, tanpa membuka pintu untuk orang luar.

| Komponen terkait | Kesamaan | Kenapa tidak cukup |
|---|---|---|
| Tombol SSO (v0.2) | Cara masuk | Butuh IdP; sekarang jadi opsi sekunder di bawah pemisah "atau" |
| Formulir token dev | Formulir | Hanya untuk pengembang |

**Struktur.** `mm-segmented` dengan dua tab (`Masuk` · `Daftar`) + tautan "Lupa kata sandi?". Daftar dan reset adalah wizard 2 langkah: (1) email → (2) kode 6 digit dari email + nama + kata sandi.

| Prop | Tipe | Keterangan |
|---|---|---|
| `mode` | `"login" \| "register" \| "reset"` | Tab aktif |
| `domains` | `string[]` | Domain yang diizinkan; ditampilkan sebagai petunjuk "Gunakan email @…" |
| `registration` | `"open" \| "directory" \| "off"` | `off` menyembunyikan tab Daftar |
| `sso` | `boolean` | Menampilkan tombol SSO di bawah pemisah |
| `onSubmit` | per langkah | Engine yang memvalidasi; UI hanya pra-cek format |

| State | Perilaku |
|---|---|
| Domain tidak diizinkan | Galat di field email **sebelum** kode dikirim: "Pendaftaran hanya untuk email @…" |
| Kode terkirim | Banner info netral: "Jika email ini bisa didaftarkan, kode dikirim ke …". Kalimat yang sama untuk email yang sudah/belum terdaftar (**anti-enumerasi**) |
| Kode salah / kedaluwarsa | Galat di CodeInput, sisa percobaan tidak ditampilkan |
| Masuk gagal | Satu pesan untuk semua sebab: "Email atau kata sandi salah" |
| Akun terkunci | "Terlalu banyak percobaan. Coba lagi dalam 15 menit." |
| Memproses | Tombol `aria-busy`, label tetap ("Masuk…") |

**CodeInput** (`mm-otp`): satu `<input inputmode="numeric" autocomplete="one-time-code" maxlength="6">`, bukan 6 kotak terpisah (lebih ramah pembaca layar dan tempel-salin).

**Kata sandi:** minimal 10 karakter, tanpa aturan komposisi (NIST SP 800-63B). Tombol "Tampilkan" (`aria-pressed`). `autocomplete="current-password"` / `"new-password"`.

**Aksesibilitas.** Tab: `role="tablist"`, panah kiri/kanan berpindah. Setiap langkah wizard memindahkan fokus ke judul langkah. Galat diumumkan `role="alert"`.

### 4.19 Komponen baru: DomainPolicy (Admin)

**Masalah.** Admin TI perlu membatasi siapa yang boleh daftar tanpa mengubah konfigurasi server.

- **TokenList** (`mm-tokenlist`): domain sebagai chip dengan tombol hapus (`aria-label="Hapus domain contoh.co.id"`). Input tambah memvalidasi format domain (huruf kecil, tanpa `@`, tanpa wildcard).
- **Kebijakan pendaftaran** (radio): *Terbuka untuk domain diizinkan* · *Hanya yang sudah ada di direktori* · *Ditutup*.
- Menghapus domain terakhir saat kebijakan "Terbuka" → peringatan: pendaftaran praktis tertutup.

Aturan: pencocokan domain **persis** (`a@contoh.co.id` ✓, `a@sub.contoh.co.id` ✗ kecuali didaftarkan, `a@contoh.co.id.evil.com` ✗). Ditegakkan engine.

### 4.20 Pola baru: RoleNav + SubNav (D-010)

Satu aplikasi web; menu tumbuh sesuai peran. **Engine yang menegakkan**, menu hanya cermin.

| Peran | Menu | Isi |
|---|---|---|
| Semua karyawan | Rapat saya · Privasi Saya | — |
| `dpo` | + **DPO** | Permintaan hak subjek data, Log audit |
| `admin` | + **Admin** | Pengguna, Domain & pendaftaran, Perangkat ruangan, Glosarium, Retensi |

**Pemisahan tugas:** admin tidak melihat log audit maupun isi permintaan DSR (yang bisa memuat data pribadi). Satu orang boleh memegang dua peran, tapi bawaan sistem memisahkannya.

`mm-subnav`: tautan (bukan tab) dengan `aria-current="page"`, supaya setiap bagian punya URL sendiri (`#/admin/perangkat`).

### 4.21 Komponen baru: DSRQueue + SlaBadge + SlaSummary (DPO)

**Masalah.** Kewajiban jawab 3×24 jam (Ps. 6–9, 32, 40) harus terlihat, bukan diingat.

**SlaBadge** (`mm-sla`), selalu ikon + teks + waktu:

| Varian | Kondisi | Teks |
|---|---|---|
| `--overdue` | lewat tenggat, belum selesai | "Terlambat 5 jam" |
| `--soon` | sisa ≤24 jam | "Sisa 18 jam" |
| `--ok` | sisa >24 jam | "Sisa 61 jam" |
| `--done` | selesai/ditolak | "Selesai 2 Des" |

**SlaSummary** (`mm-stats`): Terlambat (tone `danger`) · ≤24 jam (`warning`) · Menunggu · Diproses. Angka adalah tombol filter.

**DSRQueue:** urut tenggat terdekat. Baris: jenis, pemohon, rapat terkait, SlaBadge, status. Detail: keterangan pemohon + aksi **Mulai proses** · **Selesai** · **Tolak**. Selesai/Tolak **wajib** menulis jawaban untuk pemohon (tampil di Privasi Saya).

### 4.22 Komponen baru: AuditLogTable (di atas DataTable)

**DataTable** (`mm-table` dalam `mm-table-wrap`): pembungkus gulir bisa difokus (`tabindex="0"`, `role="region"`, `aria-label`) — temuan axe di ponsel. Header `scope="col"`, angka/waktu `tabular-nums`.

**AuditLogTable:** kolom Waktu · Pelaku · Aksi · Objek · Rincian. Filter: aksi, pelaku, rentang tanggal. Paginasi "Muat lebih banyak" (kursor, bukan nomor halaman, karena log terus bertambah). Tombol **Periksa integritas** → banner hasil: "Rantai audit utuh (1.284 catatan)" atau "Rusak mulai catatan #812".

Aturan: tabel ini **hanya baca**. Tidak ada aksi hapus/edit di UI mana pun (append-only, Ps. 31).

### 4.23 Komponen baru: OneTimeSecret (pairing perangkat)

**Masalah.** Token perangkat ruangan hanya boleh terlihat sekali (engine menyimpan hash-nya saja).

`mm-secret`: kode monospace + tombol **Salin** + banner peringatan "Token ini hanya ditampilkan sekali. Masukkan ke tablet ruangan sekarang." Tombol tutup bertuliskan **"Sudah saya simpan"**. Setelah ditutup, token tidak bisa dilihat lagi; yang bisa hanya mencabut lalu memasangkan ulang.

### 4.24 Pola: DestructiveConfirm (v0.3, sebelumnya hanya aturan)

Untuk aksi **permanen** (hapus sidik suara, cabut perangkat). Dialog dengan akibat yang jelas + kolom "Ketik **HAPUS** untuk melanjutkan"; tombol `mm-btn--danger` aktif hanya bila cocok (tidak peka huruf besar/kecil, spasi diabaikan). Aksi yang bisa dibatalkan (nonaktifkan pengguna, jeda) **tidak** memakai pola ini.

### 4.25 Arah visual: "dokumen kerja" (v0.4, redesign anti-slop)

Review UI v0.3 menemukan pola yang membuat layar terlihat seperti template buatan AI. Semuanya diganti; aturan ini berlaku untuk layar baru.

| Ditemukan di v0.3 | Diganti dengan (v0.4) | Implementasi |
|---|---|---|
| Garis aksen ungu 4px di kiri kartu Privasi Saya & wizard | Bagian dipisah garis tipis di atas; judul di kolom kiri (≥900 px) | `Section` (`.sec`, `.sec--split`) |
| Semua isi dibungkus kartu, kartu di dalam kartu | Halaman putih, baris dipisah garis (`.rows`, `.consent-list`); kartu hanya untuk kandidat keputusan/tugas | `.panel` kini tanpa bingkai |
| Ikon hiasan di setiap judul bagian | Judul teks saja; ikon hanya bila bermakna (sumber pembicara, tombol Tandai, tombol ikon) | — |
| Paragraf pengantar di bawah setiap H1 | Dihapus; fakta penting jadi satu baris meta | `.meta` |
| Kotak KPI angka besar (DPO) | Satu baris angka mono + label | `mm-stats` / `mm-stat` |
| Pil berwarna untuk semua status | Teks + titik 7px; pil hanya untuk yang butuh tindakan (terlambat, ≤24 jam, mode demo, rahasia, merekam) | `mm-status`, `mm-sla--ok/done` polos |
| Plus Jakarta Sans + teal + radius 10–16px + bayangan | IBM Plex Sans/Mono + tinta gelap + radius 4–8px, datar | tokens.json v3 |
| Pemisah "·" di teks terjemahan dan kode | Koma/titik dua di teks; baris meta memakai komponen `Meta`: "/" visual (`aria-hidden`) + koma `sr-only`, jadi pembaca layar mendengar jeda | `Meta`, `.meta__sep` |
| Login: kartu di tengah layar kosong | Form rata kiri + catatan produk singkat (data di server kantor, sidik suara opt-in, notulis memeriksa, retensi) | `.auth` |
| Ikon dalam lingkaran berwarna di setiap dialog | Tanpa ikon; nada privasi/hapus = satu baris teks di atas judul ("Data pribadi", "Tidak bisa dibatalkan") | `mm-dialog__kicker` |

Yang **tidak** berubah: token terkunci (`recording`, `privacy`, `unknown`, `ai`), palet pembicara, target sentuh (tombol kecil naik ke 44 px pada `pointer: coarse`), kontras AA (diperiksa axe di terang/gelap, desktop & 390 px).

## 5. Pola

| Pola | Aturan |
|---|---|
| **Layered notice** | Lapis 1: ≤2 kalimat. Lapis 2: tujuan, data, retensi, akses, hak, kontak DPO. Lapis 3: kebijakan lengkap. |
| **Just-in-time consent** | Tanya saat fitur pertama dipakai, bukan saat daftar akun |
| **Equal-weight choice** | Dua pilihan dengan bobot visual sama. Esc = opsi paling privat. |
| **Suggestion styling** | Outline putus-putus + "Saran:" + **alasan** (pola yang cocok) untuk semua keluaran aturan yang belum dikonfirmasi |
| **AI provenance** | Ikon `sparkles` + warna `--mm-ai` + label "AI lokal" **dikunci** hanya untuk teks dari AI generatif lokal (opsional). Tidak boleh dipakai untuk keluaran aturan. |
| **Mark, don't guess** (D-006) | Tombol Tandai saat rapat adalah sumber utama keputusan/tugas. Aturan hanya melengkapi. |
| **Consent before capture** (D-003) | Tidak ada state "merekam" tanpa check-in lengkap. Fallback selalu tersedia: Catatan Manual. |
| **Bilingual respect** (D-007) | Istilah Inggris ditampilkan apa adanya. Pencarian & glosarium mengenali kedua bahasa. |
| **Honest unknown** | Tidak dikenal = state resmi, bukan error |
| **Trace to source** | Setiap butir MoM punya tautan ke timestamp transkrip & audio |
| **Undo over confirm** | Edit/rename/merge pakai undo 10 detik. Konfirmasi dialog hanya untuk penghapusan permanen (`DestructiveConfirm`: ketik "HAPUS"). |
| **SLA visible** | Setiap permintaan hak subjek data menampilkan tenggat & status (SlaBadge, 4.21) |
| **No enumeration** (v0.3) | Daftar, lupa sandi, dan masuk memberi pesan yang sama apa pun keadaan akunnya |
| **Domain gate** (v0.3) | Pembatasan domain diumumkan sebelum kode dikirim; ditegakkan engine |
| **Separation of duties** (v0.3) | Admin mengelola sistem, DPO mengawasi. Log audit & isi DSR hanya untuk DPO |
| **Show once** (v0.3) | Rahasia (token perangkat) ditampilkan sekali dengan peringatan, lalu hanya bisa dicabut |
| **Empty & error states** | Pesan menjelaskan apa yang terjadi + langkah berikut. Kegagalan engine tidak boleh menghapus rekaman yang sudah ada. |

## 6. Aksesibilitas (target WCAG 2.2 AA)

- Kontras teks semua token ≥4.5:1 (sudah diverifikasi di 3.1). Elemen non-teks ≥3:1.
- Semua state punya ikon + teks, tidak hanya warna.
- Review bisa sepenuhnya dengan keyboard (lihat 4.6), fokus terlihat (outline 2px `--mm-brand`).
- Transkrip: `<article>` per segmen. Nama pembicara dan timestamp dibacakan sebelum teks.
- Indikator rekam: `role="status"`. Toast tidak menghilang <5 detik dan bisa dijeda.
- Target sentuh ≥44px di recorder mobile. Mendukung zoom 200% tanpa scroll horizontal.

## 7. Contoh kode (React + TypeScript)

```tsx
// ui/src/components/SpeakerChip/SpeakerChip.tsx
import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { AudioWaveform, AtSign, UserCheck, CircleHelp } from "lucide-react";
import styles from "./SpeakerChip.module.css";

type Source = "voiceprint" | "name_mention" | "manual" | "unknown";

const META: Record<Source, { icon: typeof AtSign; hint: string; suggestion: boolean }> = {
  voiceprint:   { icon: AudioWaveform, hint: "dikenali dari sidik suara", suggestion: false },
  manual:       { icon: UserCheck,     hint: "dikonfirmasi manual",        suggestion: false },
  name_mention: { icon: AtSign,        hint: "disebut namanya, perlu konfirmasi", suggestion: true },
  unknown:      { icon: CircleHelp,    hint: "belum dikenali",             suggestion: true },
};

export function SpeakerChip({ name, source, colorIndex, onRename, onNotMe }: {
  name: string; source: Source; colorIndex?: number;
  onRename: () => void; onNotMe: () => void;
}) {
  const { icon: Icon, hint, suggestion } = META[source];
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger
        className={styles.chip}
        data-source={source}
        style={!suggestion && colorIndex !== undefined ? { ["--spk-color" as string]: `var(--mm-spk-${colorIndex})` } : undefined}
        aria-label={`${suggestion && source !== "unknown" ? "Saran: " : ""}${name}, ${hint}. Buka menu`}
      >
        <Icon aria-hidden size={14} />
        {source === "name_mention" && <span className={styles.prefix}>Saran:</span>}
        {name}
      </DropdownMenu.Trigger>
      <DropdownMenu.Content className={styles.menu}>
        <DropdownMenu.Item onSelect={onRename}>Beri/ganti nama (semua ucapan)</DropdownMenu.Item>
        <DropdownMenu.Item onSelect={onNotMe}>Ini bukan saya</DropdownMenu.Item>
      </DropdownMenu.Content>
    </DropdownMenu.Root>
  );
}
```

```css
/* SpeakerChip.module.css */
.chip{display:inline-flex;align-items:center;gap:4px;font:500 14px/20px var(--mm-font);
  padding:2px 8px;border-radius:var(--mm-radius-sm);border:1px solid transparent;color:#fff;background:var(--spk-color)}
.chip[data-source="name_mention"],.chip[data-source="unknown"]{background:transparent;border-style:dashed}
.chip[data-source="name_mention"]{color:var(--mm-text);border-color:var(--mm-text-2);font-style:italic}
.chip[data-source="unknown"]{color:var(--mm-unknown);border-color:var(--mm-unknown)}
.chip:focus-visible{outline:2px solid var(--mm-brand);outline-offset:2px}
```

## 8. Tata kelola

- Versi semantik: `0.x` = boleh berubah. `1.0` dikunci setelah uji usability pertama.
- Token domain (`recording`, `privacy`, `unknown`) **tidak boleh** dipakai ulang untuk makna lain. Lint/review wajib menolaknya.
- **v0.3 (temuan audit):** dua pelanggaran ditemukan & diperbaiki. (1) Pesan galat memakai `recording-tint` → kini `danger-tint`. (2) Ikon dialog (`mm-dialog__icon`) berwarna `privacy` untuk **semua** dialog → kini netral (`brand`) secara default; `mm-dialog__icon--privacy` hanya untuk persetujuan/biometrik/hak subjek data, `--danger` untuk aksi permanen.
- **v0.4 (redesign anti-slop):** `mm-dialog__icon*` dihapus dan diganti `mm-dialog__kicker`; `mm-status` menjadi teks + titik; `mm-stats` sebaris; tabel tanpa bingkai luar. Lihat §4.25. Pemeriksaan layar baru: `aitk slop` + daftar §4.25 saat review.
- **Label form:** petunjuk & galat berada di luar `<label>` dan dihubungkan dengan `aria-describedby`; `<select>` memakai `label[for]` (bukan dibungkus), supaya nama aksesibel tidak ikut membaca opsi/petunjuk.
- Komponen baru masuk lewat dokumen `extend` (format seperti 4.2–4.4) + review UX & DPO untuk komponen yang menyentuh data pribadi.

## 9. Pertanyaan terbuka

Terjawab: framework = **React** (D-004). Varian kiosk ruang rapat = **ya, P0** (RoomRecorder, D-005).

- Ambang tampilan keyakinan "sedang" diambil dari hasil PoC engine.
- Ukuran tablet acuan ruang rapat (10" vs 13") dan dudukannya. Ini terkait O-001 anggaran perangkat.
- Teks UI berbahasa Inggris (untuk tamu asing): perlu di fase 1 atau menyusul?
