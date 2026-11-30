# ui/review-web — Web review notulen (React)

> Status: **v0.1 jalan**, dengan mock engine (default) atau engine sungguhan. Verifikasi:
> - 10 unit test
> - e2e mock + axe (terang & gelap, desktop & ponsel)
> - integrasi dengan `engine/` (`tests/e2e/integration.spec.ts`)

Notulis (organizer rapat) memeriksa hasil engine lalu **menerbitkan** notulen. Semua kandidat keputusan/tugas berasal dari **rule engine** (D-006). Layar ini hanya menampilkan saran beserta alasannya; manusia yang memutuskan.

## Alur

```
Rapat saya → Buka review
  ├─ Perlu dicek (antrean, urut dampak): PIC tugas → kandidat keputusan → pembicara tak dikenal → saran nama → ucapan berisiko
  ├─ Transkrip: chip pembicara (sumber + keyakinan), koreksi glosarium bergaris bawah, putar potongan audio, edit teks
  ├─ Draf notulen: keputusan & tugas (Konfirmasi / Edit / Abaikan / Sumber), PIC & tenggat, tambah manual, catatan
  └─ Siap diterbitkan? (cek dari SERVER) → Terbitkan → snapshot notulen berversi, draf terkunci
```

Keyboard: `J`/`K` pindah item, `Enter` aksi utama, `E` lompat ke item, `Spasi` putar 5 detik.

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

```bash
npm install
```

```bash
npm run dev
```

Buka http://localhost:5174. Tanpa `VITE_ENGINE_URL`, app memakai engine tiruan (badge "Mode demo · data contoh").

Ke engine sungguhan (lihat `engine/README.md`):

```bash
cd ../../engine && .venv/bin/mm-engine seed-demo --review-sample
```

```bash
.venv/bin/mm-engine issue-user-token --person u-rina
```

```bash
.venv/bin/uvicorn mindminutes_engine.api:create_app --factory --port 8000
```

```bash
VITE_ENGINE_URL=http://localhost:8000 npm run dev
```

Masukkan token dari `issue-user-token` di layar masuk. Port 5174/4174 sudah ada di default `MM_CORS_ORIGINS` engine.

## Perintah

| Perintah | Fungsi |
|---|---|
| `npm run dev` / `build` / `preview` | Dev server (5174) / build produksi / preview (4174) |
| `npm run typecheck` | Token design system + `tsc` |
| `npm test` | Unit test (Vitest): logika antrean, aturan mock = aturan server, `CandidateCard` |
| `npm run e2e` | Playwright + axe dengan mock: review → terbit → notulen, tema terang/gelap, ponsel 390 px |
| `VITE_ENGINE_URL=… MM_ENGINE_URL=… MM_USER_TOKEN=… MM_PEER_TOKEN=… npx playwright test integration --trace off` | Integrasi dengan engine sungguhan. Mengubah data: jalankan pada engine yang baru di-seed. Langkah lengkap ada di kepala file spec. |

## Konfigurasi

| Variabel | Fungsi |
|---|---|
| `VITE_ENGINE_URL` | URL engine on-prem. Kosong = mock. |

Token pengguna disimpan di `localStorage['mm.userToken']`. Ini **mode PoC**. Produksi wajib SSO/OIDC perusahaan dengan token berumur pendek (lihat TODO).

## Struktur

| Path | Isi |
|---|---|
| `src/api/` | Kontrak `ReviewClient`, klien HTTP, mock (aturan sama dengan server) |
| `src/review/queue.ts` | Antrean review: logika murni, tanpa AI |
| `src/components/` | `Transcript`, `CandidateCard`, `ReviewQueue`/`PublishGate`, `SpeakerChip`, `RenameDialog`, `Modal`, `Toast` |
| `src/screens/` | `ReviewScreen`, `MeetingList`, `MinutesView`, `LoginScreen` |
| `src/i18n/id.json` | Semua teks UI (Bahasa Indonesia) |
| `src/styles/app.css` | Tata letak. Komponen inti dari `ui/design-system` (token di-generate oleh `../design-system/build-tokens.mjs`). |

## Belum dikerjakan (TODO)

- [ ] SSO/OIDC menggantikan token PoC. Token jangan di `localStorage` di produksi (risiko XSS); pakai cookie `HttpOnly` + `SameSite` dari gateway.
- [ ] "Privasi Saya" (peserta): lihat/unduh data sendiri, tarik persetujuan, laporan "bukan saya" dari layar (API `POST /segments/{id}/not-me` sudah ada).
- [ ] "Tugas saya" lintas rapat + pengingat tenggat.
- [ ] Koreksi pasca-terbit sebagai versi baru (engine sudah menaikkan `version`; UI belum punya alur "buka ulang").
- [ ] Ekspor notulen (PDF/DOCX) dari snapshot.
- [ ] Storybook komponen review.
