# ui/review-web — Aplikasi web MindMinutes (React)

> Status: **v0.4 jalan** (tampilan "dokumen kerja", design system v0.4 §4.25), dengan mock engine (default) atau engine sungguhan. Verifikasi:
> - 16 unit test; e2e wizard sidik suara memakai mikrofon tiruan Chromium (file WAV sebagai input)
> - e2e mock + axe (terang & gelap, desktop & ponsel): masuk/daftar, review → terbit, Privasi Saya, konsol Admin & DPO
> - integrasi browser ↔ engine dengan **masuk email** (`tests/e2e/integration-email.spec.ts`): daftar dengan kode dari email, batas domain, konsol Admin & DPO, jawaban DSR sampai ke pemohon, reset sandi, pendaftaran ditutup
> - integrasi browser ↔ engine ↔ IdP OIDC (`tests/e2e/integration.spec.ts`), dengan IdP tiruan **dan Keycloak 26.0.7**: login SSO, cookie sesi, CSRF, review, Privasi Saya, akun tak terdaftar/belum terverifikasi, logout yang mengakhiri sesi SSO

Satu aplikasi, menu sesuai peran (D-010):
- **Masuk/daftar dengan email kantor** (D-009), SSO perusahaan sebagai opsi.
- **Konsol DPO** (peran `dpo`): permintaan hak subjek data dengan SLA, log audit + verifikasi integritas.
- **Konsol Admin** (peran `admin`): pengguna & peran, domain & pendaftaran, perangkat ruangan (token sekali tampil), glosarium, retensi.
- **Review notulen**: notulis memeriksa hasil engine lalu **menerbitkan** notulen. Kandidat keputusan/tugas berasal dari **rule engine** (D-006); layar ini menampilkan saran beserta alasannya, manusia yang memutuskan.
- **Privasi Saya**: setiap karyawan melihat dan mengendalikan data pribadinya (UU PDP), sesuai design system §4.9.

## Alur

```
Rapat saya → Buka review
  ├─ Perlu dicek (antrean, urut dampak): PIC tugas → kandidat keputusan → pembicara tak dikenal → saran nama → ucapan berisiko
  ├─ Transkrip: chip pembicara (sumber + keyakinan), koreksi glosarium bergaris bawah, putar potongan audio, edit teks
  ├─ Draf notulen: keputusan & tugas (Konfirmasi / Edit / Abaikan / Sumber), PIC & tenggat, tambah manual, catatan
  └─ Siap diterbitkan? (cek dari SERVER) → Terbitkan → snapshot notulen berversi, draf terkunci
```

Keyboard: `J`/`K` pindah item, `Enter` aksi utama, `E` lompat ke item, `Spasi` putar 5 detik.

## Masuk: email kantor (D-009) atau SSO (D-008)

**Email:** tab Masuk/Daftar. Daftar = email → kode 6 digit dari email → nama + kata sandi. Domain di luar daftar admin ditolak sebelum kode dikirim. Pesan "kode dikirim" dan "email atau kata sandi salah" sengaja sama apa pun keadaan akun (anti-enumerasi). Mode demo: kodenya selalu `123456`.

**SSO (opsional):** tombol "Masuk dengan SSO perusahaan" mengarah ke `/auth/login` engine. Setelah login di IdP, engine memasang **cookie sesi HttpOnly** (`__Host-mm_session`, SameSite=Strict) yang tidak bisa dibaca JavaScript, jadi tidak ada token di `localStorage`. Setiap request membawa `X-Requested-With: mindminutes` untuk cek CSRF engine.

**UI dan API wajib satu origin.** Dev/preview: proxy Vite meneruskan `/v1` dan `/auth` ke `VITE_ENGINE_URL`. Produksi: reverse proxy (contoh Caddy di `engine/README.md`).

Formulir token hanya muncul bila engine mengizinkan token PoC (dev tanpa IdP). Pesan galat login (`?login_error=`) dipetakan ke teks yang aman, lalu dihapus dari URL.

## Privasi Saya (`#/privasi`)

| Kartu | Isi | Efek di engine |
|---|---|---|
| Sidik suara | Status, terakhir dipakai, tanggal hapus otomatis; **Rekam sidik suara** / **Rekam ulang** (wizard 5 langkah, `#/privasi/sidik-suara`); **Jeda** / **Lanjutkan**; **Hapus permanen** (ketik HAPUS) | Jeda: dikecualikan dari identifikasi. Hapus: vektor dihapus + persetujuan ditarik. |
| Persetujuan saya | Rekaman, sidik suara, AI lokal: tarik/beri semudah satu klik (dengan konfirmasi yang menjelaskan akibat); riwayat + **tanda terima** JSON | Append-only, tercatat di audit |
| Rapat tempat saya teridentifikasi | Jumlah ucapan atas nama saya per sumber; lihat ucapan **saya saja**; **Ini bukan saya** | Atribusi langsung dicabut, notulis diberi tanda |
| Unduh data saya | JSON | Tanpa vektor biometrik |
| Permintaan lain | Koreksi/hapus/batasi/keberatan + rapat terkait; status & **tenggat SLA** | Antrean DPO (sementara via CLI) |
| Riwayat akses data saya | Siapa memutar audio rapat saya, memberi nama/mengedit ucapan saya, login, dll. | Dari audit berantai hash |

## Aturan yang ditegakkan engine, bukan UI

UI hanya menampilkan. Semua aturan di bawah juga diuji langsung lewat API di tes integrasi.

| Aturan | Di engine |
|---|---|
| Draf hanya untuk organizer rapat | `403` untuk pengguna lain |
| Tugas wajib punya PIC sebelum dikonfirmasi; PIC harus peserta hadir | `422` |
| Terbit diblokir bila ada tugas tanpa PIC, kandidat keputusan belum diputuskan, atau keputusan/tugas dari "Pembicara tidak dikenal" | `409 checks_failed` |
| Setelah terbit, draf terkunci | `409` |
| Notulen terbit bisa dibaca peserta; transkrip tidak | `200` / `403` |
| Audio: ≤60 detik per permintaan, hanya organizer, `410` bila sudah dihapus retensi. **Setiap pemutaran tercatat di audit** (`audio.played`) | — |
| Beri nama pembicara = label untuk seluruh cluster. **Tidak membuat sidik suara.** | — |

## Menjalankan

Butuh Node 20, 22, atau ≥24 (syarat Vitest 4).

```bash
npm install
```

```bash
npm run dev
```

Buka http://localhost:5174. Tanpa `VITE_ENGINE_URL`, app memakai engine tiruan (badge "Mode demo, data contoh").

Ke engine sungguhan dengan login SSO (IdP tiruan untuk dev, lihat `engine/README.md`):

```bash
cd ../../engine && .venv/bin/mm-engine seed-demo --review-sample
```

```bash
.venv/bin/python devtools/dev_idp.py --port 8090 --redirect http://localhost:5174/auth/callback
```

```bash
MM_OIDC_ISSUER=http://localhost:8090 MM_OIDC_CLIENT_ID=mindminutes-web MM_OIDC_CLIENT_SECRET=dev-secret .venv/bin/uvicorn mindminutes_engine.api:create_app --factory --port 8000
```

```bash
VITE_ENGINE_URL=http://localhost:8000 npm run dev
```

Buka http://localhost:5174, klik "Masuk dengan SSO perusahaan", pilih pengguna demo (mis. Rina = notulis, Budi = peserta dengan sidik suara demo).

## Perintah

| Perintah | Fungsi |
|---|---|
| `npm run dev` / `build` / `preview` | Dev server (5174) / build produksi / preview (4174) |
| `npm run typecheck` | Token design system + `tsc` |
| `npm test` | Unit test (Vitest): logika antrean, aturan mock = aturan server, `CandidateCard`, layar masuk |
| `npm run e2e` | Playwright + axe dengan mock: review → terbit → notulen, Privasi Saya, tema terang/gelap, ponsel 390 px |
| `MM_E2E_SSO=1 VITE_ENGINE_URL=http://localhost:8077 npx playwright test integration --trace off` | Integrasi browser ↔ engine ↔ dev IdP. Mengubah data: jalankan pada engine yang baru di-seed. Langkah lengkap ada di kepala file spec. |
| `MM_E2E_EMAIL=1 MM_E2E_OUTBOX=$MM_DATA_DIR/outbox VITE_ENGINE_URL=http://localhost:8077 npx playwright test integration-email --trace off` | Integrasi masuk email + konsol dengan engine sungguhan (kode dibaca dari outbox engine). Langkah lengkap di kepala file spec. |
| `MM_E2E_VOICE=1 MM_E2E_VOICE_WAV=…/one_reader.wav MM_E2E_VOICE_EXPECT=ok MM_E2E_OUTBOX=… VITE_ENGINE_URL=… npx playwright test integration-voice --trace off` | Wizard dengan **suara manusia** (WAV diputar sebagai mikrofon Chromium) ke engine dengan model WeSpeaker. `MM_E2E_VOICE_EXPECT=multiple_voices` untuk file dua pembaca. |
| tambah `MM_E2E_IDP=keycloak MM_E2E_IDP_PASSWORD=…` | Sama, dengan form login **Keycloak sungguhan** (realm dari `engine/devtools/keycloak_dev_realm.py`). Termasuk cek bahwa setelah "Keluar", masuk lagi wajib isi sandi. |

## Konfigurasi

| Variabel | Fungsi |
|---|---|
| `VITE_ENGINE_URL` | Kosong = mock. Terisi = engine sungguhan: klien memakai path relatif (`/v1`, `/auth`), dan server dev/preview mem-proxy ke URL ini. Di produksi cukup diisi (mis. `/`) karena reverse proxy yang meneruskan. |

Mode token PoC (hanya dev tanpa IdP) menyimpan token di `localStorage['mm.userToken']`. Dengan SSO, tidak ada token di browser.

## Struktur

| Path | Isi |
|---|---|
| `src/api/` | Kontrak `ReviewClient`, klien HTTP, mock (aturan sama dengan server) |
| `src/review/queue.ts` | Antrean review: logika murni, tanpa AI |
| `src/components/` | `Transcript`, `CandidateCard`, `ReviewQueue`/`PublishGate`, `SpeakerChip`, `RenameDialog`, `Modal`, `Toast` |
| `src/screens/` | `AuthScreen`, `ReviewScreen`, `MeetingList`, `MinutesView`, `PrivacyCenter`, `DpoConsole`, `AdminConsole` |
| `src/components/console.tsx` | `SlaBadge`, `DestructiveConfirm`, `OneTimeSecret`, `SubNav` (design system §4.20–4.24) |
| `src/i18n/id.json` | Semua teks UI (Bahasa Indonesia) |
| `src/styles/app.css` | Tata letak. Komponen inti dari `ui/design-system` (token di-generate oleh `../design-system/build-tokens.mjs`). |

## Belum dikerjakan (TODO)

- [x] SSO/OIDC (BFF + cookie HttpOnly), tanpa token di browser.
- [x] "Privasi Saya": 6 kartu sesuai design system §4.9.
- [x] Wizard rekam sidik suara (VoiceEnrollment §4.10) + meter kualitas (dipakai bersama perekam lewat `ui/shared/audio/quality.ts`).
- [ ] Unduh data dalam DOCX/PDF (sekarang JSON).
- [x] Peringatan sesi akan habis: dialog 5 menit sebelum habis ("Tetap masuk" / "Keluar"), sesi habis → layar masuk lalu kembali ke halaman yang sama; catatan review tersimpan otomatis 2,5 detik setelah berhenti mengetik.
- [ ] "Tugas saya" lintas rapat + pengingat tenggat.
- [x] Koreksi pasca-terbit sebagai versi baru: "Koreksi notulen" (organizer) → review lagi → terbit versi N+1 dengan catatan koreksi wajib; peserta melihat versi lama sampai koreksi terbit; riwayat versi di halaman notulen.
- [x] Ekspor notulen PDF/DOCX dari snapshot (unduh per versi di halaman notulen; dibuat engine, tercatat di audit). Mode demo tanpa engine hanya menampilkan keterangan.
- [ ] Storybook komponen review.
