# MindMinutes Design System v0.1 — "Jujur, Tenang, Terkendali"

> Mode: `/design-system extend`. Repo masih greenfield, jadi belum ada yang bisa diaudit, dan sistem ini didesain dari nol.
> Kebutuhan sumbernya ada di `01-kebutuhan-ux-pdp.md`. Semua aset **bebas biaya & lisensi terbuka**, sesuai target "tanpa biaya berulang".

## 1. Prinsip sistem

1. **Status privasi selalu terlihat, tidak pernah mengejutkan.** Rekam, biometrik, dan retensi punya token warna dan ikon yang **dikunci** untuk makna itu saja.
2. **Ketidakpastian adalah komponen kelas satu.** Confidence, sumber identitas, dan "tidak dikenal" punya varian visual resmi, bukan improvisasi tiap layar.
3. **Saran ≠ fakta.** Semua keluaran AI yang belum dikonfirmasi memakai gaya *saran* yang sama di seluruh aplikasi.
4. **Tidak bergantung warna saja.** Setiap state punya ikon + teks (WCAG 1.4.1).
5. **Konsistensi > kreativitas.** Layar baru wajib menyusun dari komponen yang ada. Pola baru masuk lewat proses `extend`.

## 2. Fondasi bebas biaya

| Aset | Pilihan | Lisensi | Biaya |
|---|---|---|---|
| Font UI | **Plus Jakarta Sans** (dirancang di Jakarta) | SIL OFL 1.1 | Gratis, *self-host* file font (tanpa CDN pihak ketiga) |
| Font angka/timestamp | Plus Jakarta Sans `font-variant-numeric: tabular-nums` | — | — |
| Ikon | **Lucide** | ISC | Gratis |
| Komponen dasar (saran) | Headless/primitive open-source (mis. Radix UI / shadcn untuk React, atau Blade + Alpine untuk Laravel) | MIT | Gratis |
| Desain | Penpot (self-host) atau Figma free | MPL / freemium | Opsional |

Pemilihan framework UI belum diputuskan. Token di bawah berupa CSS custom properties, jadi bisa dipakai di React maupun Laravel/Blade.

## 3. Design tokens

### 3.1 Warna

Semua pasangan di bawah sudah **dihitung** contrast ratio-nya (rumus WCAG 2.x). Nilai = rasio vs `bg` / vs `surface`. Target AA teks normal ≥4.5:1.

**Netral & brand**

| Token | Light | Rasio | Dark | Rasio |
|---|---|---|---|---|
| `--mm-bg` | `#FFFFFF` | — | `#0F1218` | — |
| `--mm-surface` | `#F6F7F9` | — | `#171B23` | — |
| `--mm-border` | `#E3E6EB` | (dekoratif) | `#2A303B` | (dekoratif) |
| `--mm-text` | `#14171F` | 17.9 / 16.7 | `#ECEEF2` | 16.1 / 14.9 |
| `--mm-text-2` | `#4A5160` | 8.0 / 7.4 | `#A9B0BD` | 8.6 / 7.9 |
| `--mm-brand` | `#0F6E66` (teal) | 6.1 / 5.7 | `#3CC7B6` | 9.0 / 8.2 |

**Semantik umum**

| Token | Light | Rasio | Dark | Rasio |
|---|---|---|---|---|
| `--mm-success` | `#067647` | 5.7 / 5.3 | `#47CD89` | 9.3 / 8.5 |
| `--mm-warning` | `#9A4A07` | 6.3 / 5.8 | `#F7B04A` | 10.1 / 9.3 |
| `--mm-danger` | `#B42318` | 6.6 / 6.1 | `#F97066` | 6.7 / 6.2 |
| `--mm-info` | `#175CD3` | 6.0 / 5.6 | `#6AA8FF` | 7.7 / 7.1 |

**Semantik domain (dikunci, tidak boleh dipakai untuk makna lain)**

| Token | Makna tunggal | Light | Rasio | Dark | Rasio |
|---|---|---|---|---|---|
| `--mm-recording` | Sedang merekam | `#C8251A` | 5.6 / 5.2 | `#FF6B5E` | 6.7 / 6.2 |
| `--mm-privacy` | Data biometrik / persetujuan / hak subjek data | `#5B3CC4` | 7.3 / 6.8 | `#A995F7` | 7.4 / 6.8 |
| `--mm-unknown` | Pembicara tidak dikenal / belum pasti | `#5E6573` | 5.9 / 5.5 | `#9AA1AD` | 7.2 / 6.6 |

Teks putih di atas tombol: brand 6.1, recording 5.6, privacy 7.3 (semua lolos AA).

**Palet pembicara (12 warna kategorikal)** untuk avatar dengan inisial putih. Rasio inisial putih: 5.7–7.9, semua lolos AA.

`#1D4ED8 #B42318 #067647 #7A2E9E #9A4A07 #0F6E66 #B4235F #4338CA #3F6212 #155E75 #6B4E16 #475467`

Aturan: warna pembicara **selalu** didampingi inisial + nama. Pembicara tak dikenal **tidak** mendapat warna palet, tapi memakai `--mm-unknown` dengan border putus-putus.

### 3.2 Tipografi

| Token | Ukuran/line-height | Pakai untuk |
|---|---|---|
| `--mm-font` | "Plus Jakarta Sans", system-ui, sans-serif | Semua |
| `--mm-text-xs` | 12/16 | Metadata, timestamp |
| `--mm-text-sm` | 14/20 | Label, chip, tabel |
| `--mm-text-md` | 16/24 | Body UI |
| `--mm-text-transcript` | 17/28 | Baca transkrip panjang (keterbacaan) |
| `--mm-text-lg` | 20/28 | Judul seksi |
| `--mm-text-xl` | 24/32 | Judul halaman |
| `--mm-text-2xl` | 30/38 | Judul MoM terbit |

Bobot: 400 body, 500 label, 600 judul. Angka dan timestamp: `tabular-nums`.

### 3.3 Spasi, radius, elevasi, motion

| Kategori | Token |
|---|---|
| Spasi (basis 4) | `--mm-space-1..10` = 4, 8, 12, 16, 20, 24, 32, 40, 48, 64 px |
| Radius | `--mm-radius-sm` 6px (chip), `--mm-radius-md` 10px (kartu, input), `--mm-radius-lg` 16px (dialog), `--mm-radius-full` (avatar, indikator) |
| Elevasi | `--mm-shadow-1` (kartu), `--mm-shadow-2` (popover), `--mm-shadow-3` (dialog). Di dark mode diganti border terang. |
| Motion | `--mm-dur-fast` 120ms, `--mm-dur-base` 200ms, `--mm-dur-slow` 320ms, `--mm-ease` cubic-bezier(.2,0,0,1). Pulse rekam 1600ms. |
| Target sentuh | Minimal 44×44 px (mobile recorder) |
| Reduced motion | `prefers-reduced-motion: reduce`: pulse diganti titik statis + teks "Merekam" |

### 3.4 Token sebagai kode

```css
:root {
  --mm-bg:#FFFFFF; --mm-surface:#F6F7F9; --mm-border:#E3E6EB;
  --mm-text:#14171F; --mm-text-2:#4A5160; --mm-brand:#0F6E66;
  --mm-success:#067647; --mm-warning:#9A4A07; --mm-danger:#B42318; --mm-info:#175CD3;
  --mm-recording:#C8251A; --mm-privacy:#5B3CC4; --mm-unknown:#5E6573;
  --mm-font:"Plus Jakarta Sans", system-ui, sans-serif;
  --mm-radius-sm:6px; --mm-radius-md:10px; --mm-radius-lg:16px;
  --mm-dur-fast:120ms; --mm-dur-base:200ms; --mm-ease:cubic-bezier(.2,0,0,1);
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --mm-bg:#0F1218; --mm-surface:#171B23; --mm-border:#2A303B;
    --mm-text:#ECEEF2; --mm-text-2:#A9B0BD; --mm-brand:#3CC7B6;
    --mm-success:#47CD89; --mm-warning:#F7B04A; --mm-danger:#F97066; --mm-info:#6AA8FF;
    --mm-recording:#FF6B5E; --mm-privacy:#A995F7; --mm-unknown:#9AA1AD;
  }
}
:root[data-theme="dark"] { /* nilai sama dengan blok dark di atas */ }
```

## 4. Komponen

### 4.1 Inventaris

| Komponen | Tipe | Prioritas | Status |
|---|---|---|---|
| Button, IconButton, Input, Select, Checkbox, Toggle, Dialog, Toast, Tabs, Tooltip, Table, Badge, Avatar, Skeleton | Dasar (dari library headless + token) | P0 | Adopsi |
| **RecordingIndicator** | Domain | P0 | Baru (4.2) |
| **ConsentGate / ConsentNotice** | Domain, privasi | P0 | Baru (4.3) |
| **SpeakerChip** | Domain, ketidakpastian | P0 | Baru (4.4) |
| **TranscriptSegment** | Domain | P0 | Baru (4.5) |
| **ReviewQueue** | Pola | P0 | Baru (4.6) |
| **ActionItemCard** + **PublishGate** | Domain | P0 | Baru (4.7) |
| **RetentionBadge**, **ProcessingRegionBadge** | Privasi | P0 | Baru (4.8) |
| **PrivacyCenter** (Privasi Saya), **ConsentReceipt**, **DataRequestForm** | Privasi | P0 | Baru (4.9) |
| **VoiceEnrollment** (wizard + meter kualitas) | Privasi | P1 | Baru (4.10) |
| **AudioQualityCoach** | Domain | P1 | Baru (4.11) |
| **ParticipantRoster** | Domain | P1 | Baru |
| **DestructiveConfirm** | Pola | P1 | Baru |
| **AuditLogTable**, **DSRQueue**, **IncidentNotice** | Admin/DPO | P1 | Baru |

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
| `purpose` | `recording`·`voiceprint`·`model_training` | — | Satu gate = satu tujuan |
| `summary` | teks | — | 1–2 kalimat, bahasa awam |
| `details` | sections | — | Tujuan, data, retensi, siapa yang akses, hak Anda, kontak DPO |
| `noticeVersion` | string | — | Dikirim ke engine sebagai bukti |
| `variant` | `gate` (blocking dialog)·`banner`·`inline` | `gate` | Biometrik **wajib** `gate` |
| `onDecision` | (granted: bool) | — | Kedua pilihan memanggil callback |

| Varian | Dipakai untuk |
|---|---|
| gate | Voiceprint, pelatihan model |
| banner | Notice rekam untuk peserta (non-blocking, bisa ditutup setelah dibaca) |
| inline | Notice tamu di halaman undangan |

| State | Perilaku |
|---|---|
| default | Dua tombol bobot setara: **[Setuju …]** **[Tidak sekarang]**. Tidak ada checkbox pra-centang. |
| details-open | Accordion "Detail privasi" terbuka, fokus pindah ke judul detail |
| submitting | Tombol loading, dialog tidak bisa ditutup |
| recorded | Toast "Persetujuan tersimpan · Lihat tanda terima" |

**A11y:** `role="dialog"`, `aria-modal="true"`, fokus awal ke judul, Esc = "Tidak sekarang" (bukan setuju).
**Token:** `--mm-privacy` untuk ikon perisai & aksen, tombol netral setara.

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
| `source` | `platform`·`voiceprint`·`llm_suggestion`·`manual`·`unknown` | `unknown` | Dari kontrak engine `identity_source` |
| `confidence` | 0–1 | — | Ditampilkan sebagai level, bukan angka mentah |
| `colorIndex` | 0–11 | auto | Hanya untuk identitas terkonfirmasi |
| `editable` | bool | true | Rename / "bukan saya" |

| Varian (source) | Visual | Ikon (Lucide) | Teks bantu (tooltip) |
|---|---|---|---|
| platform | Solid, warna pembicara | `video` | "Dari akun rapat online" |
| voiceprint | Solid, warna pembicara | `audio-waveform` | "Dikenali dari sidik suara · keyakinan tinggi/sedang" |
| manual | Solid, warna pembicara | `user-check` | "Dikonfirmasi oleh {nama}" |
| llm_suggestion | **Outline putus-putus**, teks miring, prefix "Saran:" | `sparkles` | "Ditebak dari konteks percakapan, perlu konfirmasi" |
| unknown | Outline putus-putus `--mm-unknown` | `circle-help` | "Belum dikenali · beri nama" |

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
| 3 | Nama confidence sedang / saran AI | Konfirmasi / Bukan |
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

Kartu-kartu berurutan, semua memakai aksen `--mm-privacy`:

1. **Sidik suara**: status (Aktif sejak … / Tidak aktif), [Rekam ulang] [Jeda] [Hapus permanen]
2. **Persetujuan saya**: daftar per tujuan + tanda terima (unduh)
3. **Rapat tempat saya teridentifikasi**: daftar + aksi "Ini bukan saya"
4. **Unduh data saya**: JSON + DOCX
5. **Permintaan lain**: formulir (koreksi/hapus/batasi/keberatan) + status & tenggat SLA
6. **Riwayat akses data saya**: siapa membuka atribusi saya, kapan

### 4.10 VoiceEnrollment (wizard)

Langkah: Penjelasan → ConsentGate(voiceprint) → Rekam 30 detik (teks bacaan Indonesia) dengan **meter kualitas** (level, bising, diam) → Engine cek kualitas → Selesai + tanda terima.

| State | Perilaku |
|---|---|
| too-quiet / too-noisy | Pesan spesifik ("Ruangan terlalu bising, coba pindah atau dekatkan mikrofon") |
| rejected | Engine menolak (mis. terdeteksi >1 suara) dan meminta ulang |
| skipped | "Tidak sekarang" selalu tersedia di setiap langkah, tanpa pengingat agresif (maks. 1 pengingat per 90 hari) |

### 4.11 AudioQualityCoach

Mengonsumsi event `recording.quality` dari engine. Muncul **hanya** saat ada masalah, tidak mengganggu:

| Kondisi dari engine | Pesan |
|---|---|
| Level rendah / jarak jauh | "Suara terdengar jauh. Letakkan perangkat di tengah meja." |
| Bising tinggi | "Bising terdeteksi. Tutup pintu atau matikan AC dekat perangkat." |
| Banyak bicara bersamaan | "Banyak yang bicara bersamaan. Notulen bagian ini bisa kurang akurat." |

## 5. Pola

| Pola | Aturan |
|---|---|
| **Layered notice** | Lapis 1: ≤2 kalimat. Lapis 2: tujuan, data, retensi, akses, hak, kontak DPO. Lapis 3: kebijakan lengkap. |
| **Just-in-time consent** | Tanya saat fitur pertama dipakai, bukan saat daftar akun |
| **Equal-weight choice** | Dua pilihan dengan bobot visual sama. Esc = opsi paling privat. |
| **Suggestion styling** | Outline putus-putus + ikon `sparkles` + "Saran:" untuk semua output AI yang belum dikonfirmasi |
| **Honest unknown** | Tidak dikenal = state resmi, bukan error |
| **Trace to source** | Setiap butir MoM punya tautan ke timestamp transkrip & audio |
| **Undo over confirm** | Edit/rename/merge pakai undo 10 detik. Konfirmasi dialog hanya untuk penghapusan permanen (`DestructiveConfirm`: ketik "HAPUS"). |
| **SLA visible** | Setiap permintaan hak subjek data menampilkan tenggat & status |
| **Empty & error states** | Pesan menjelaskan apa yang terjadi + langkah berikut. Kegagalan engine tidak boleh menghapus rekaman yang sudah ada. |

## 6. Aksesibilitas (target WCAG 2.2 AA)

- Kontras teks semua token ≥4.5:1 (sudah diverifikasi di 3.1). Elemen non-teks ≥3:1.
- Semua state punya ikon + teks, tidak hanya warna.
- Review bisa sepenuhnya dengan keyboard (lihat 4.6), fokus terlihat (outline 2px `--mm-brand`).
- Transkrip: `<article>` per segmen. Nama pembicara dan timestamp dibacakan sebelum teks.
- Indikator rekam: `role="status"`. Toast tidak menghilang <5 detik dan bisa dijeda.
- Target sentuh ≥44px di recorder mobile. Mendukung zoom 200% tanpa scroll horizontal.

## 7. Contoh kode (framework-agnostic)

```html
<button class="mm-speaker-chip" data-source="llm_suggestion" aria-haspopup="menu"
        aria-label="Saran: Budi S., ditebak dari konteks percakapan, perlu konfirmasi. Buka menu">
  <svg aria-hidden="true"><!-- lucide: sparkles --></svg>
  <span class="mm-speaker-chip__prefix">Saran:</span> Budi S.
</button>
```

```css
.mm-speaker-chip{display:inline-flex;align-items:center;gap:var(--mm-space-1,4px);
  font:500 14px/20px var(--mm-font);padding:2px 8px;border-radius:var(--mm-radius-sm);
  border:1px solid transparent;color:#fff;background:var(--spk-color)}
.mm-speaker-chip[data-source="llm_suggestion"],
.mm-speaker-chip[data-source="unknown"]{background:transparent;border-style:dashed}
.mm-speaker-chip[data-source="llm_suggestion"]{color:var(--mm-text);border-color:var(--mm-text-2);font-style:italic}
.mm-speaker-chip[data-source="unknown"]{color:var(--mm-unknown);border-color:var(--mm-unknown)}
.mm-speaker-chip:focus-visible{outline:2px solid var(--mm-brand);outline-offset:2px}
```

## 8. Tata kelola

- Versi semantik: `0.x` = boleh berubah. `1.0` dikunci setelah uji usability pertama.
- Token domain (`recording`, `privacy`, `unknown`) **tidak boleh** dipakai ulang untuk makna lain. Lint/review wajib menolaknya.
- Komponen baru masuk lewat dokumen `extend` (format seperti 4.2–4.4) + review UX & DPO untuk komponen yang menyentuh data pribadi.

## 9. Pertanyaan terbuka

- Framework UI: React (ekosistem headless lebih kaya) atau Laravel + Blade/Livewire (selaras skill tim)?
- Perlu varian kiosk/tablet khusus untuk ruang rapat?
- Ambang tampilan confidence "sedang" diambil dari hasil PoC engine (lihat hasil eksperimen).
