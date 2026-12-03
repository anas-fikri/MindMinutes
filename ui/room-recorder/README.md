# Room Recorder — perekam ruang rapat MindMinutes

React + TypeScript PWA untuk tablet/laptop bersama di ruang rapat (D-004, D-005). Fungsinya:
- consent check-in semua peserta (D-003)
- rekam audio
- tombol **Tandai Keputusan / Tugas / Penting** (D-006)
- mode **Catatan Manual** bila ada yang tidak setuju
- unggah ke Engine on-prem

> Status: **scaffold v0.1**. Jalan dengan **mock engine** (default) atau **engine sungguhan** (`engine/`, sudah diuji lewat `tests/e2e/integration.spec.ts`).

## Menjalankan

```bash
npm install
```

```bash
npm run dev
```

Buka http://localhost:5173. Tanpa `VITE_ENGINE_URL`, app memakai engine tiruan (badge "Mode demo").

| Perintah | Fungsi |
|---|---|
| `npm run dev` | Dev server (token design system di-generate otomatis) |
| `npm run build` | Typecheck + build PWA ke `dist/` |
| `npm test` | Unit test (Vitest): state machine, meter kualitas, antrean unggah, penyimpanan terenkripsi, check-in |
| `npm run e2e` | End-to-end + audit aksesibilitas axe (Playwright, mikrofon palsu, tema terang & gelap) memakai mock engine |
| `VITE_ENGINE_URL=… MM_ENGINE_URL=… MM_DEVICE_TOKEN=… npm run e2e` | Integrasi dengan engine sungguhan: QR tamu asli, consent gate, unggah webm, finish; `resilience.spec.ts`: reload di tengah rapat + finish gagal lalu terkirim sendiri |

Variabel lingkungan:

| Variabel | Arti |
|---|---|
| `VITE_ENGINE_URL` | URL Engine on-prem, mis. `https://mm.internal`. Kosong = mock engine. |
| `VITE_ROOM_ID` | ID ruangan perangkat ini (default `room-merapi-3`) |

## Arsitektur singkat

```
src/
├── engine/      types.ts (kontrak v1) · http.ts (client Engine) · mock.ts (engine tiruan) · index.ts
├── recorder/    machine.ts (state machine murni) · capture.ts (MediaRecorder) · chunkStore.ts (IndexedDB + AES-GCM)
│                uploadQueue.ts (unggah + backoff) · quality.ts (meter kualitas, logika DSP) · hooks.ts
├── components/  basics.tsx (RecordingIndicator, MarkButtons, StatusBadges, QualityCoach, Toast)
│                ConsentCheckIn.tsx · Dialogs.tsx (tamu, QR, persetujuan lisan, konfirmasi)
├── screens/     MeetingPicker · CheckInScreen · RecorderScreen · ManualAndDone
├── i18n/        id.json (semua teks UI, Bahasa Indonesia)
└── styles/      app.css + generated/ (dari ui/design-system, jangan diedit manual)
```

**Aturan yang dijaga kode ini:**

| Aturan | Di mana |
|---|---|
| Rekam hanya bila semua peserta **hadir** setuju. Peserta baru saat merekam → **jeda otomatis** sampai setuju. | `machine.ts` (+ Engine 409 sebagai penegak utama) |
| Di layar bersama, "menolak" tampil sama dengan "belum setuju", jadi penolak tidak teridentifikasi | `ConsentCheckIn.tsx` (ada tesnya) |
| Selalu ada jalan keluar setara: **Catatan Manual** tanpa audio | `CheckInScreen.tsx` |
| Audio di perangkat **terenkripsi AES-GCM 256**. Kunci non-extractable per perangkat. Potongan dihapus setelah terunggah. | `chunkStore.ts` (tes: tidak ada plaintext di IndexedDB) |
| Rekaman tidak hilang saat jaringan putus: antrean unggah dengan exponential backoff + jitter | `uploadQueue.ts` |
| Pemrosesan suara browser (AGC/noise suppression/echo cancel) **mati**: engine butuh sinyal mentah | `capture.ts` |
| Tanpa AI di client. Meter kualitas = RMS/clipping/noise floor (kelas L, D-006). | `quality.ts` |
| Service worker hanya meng-cache app shell, **tidak pernah** audio/data rapat | `vite.config.ts` |
| Font di-self-host (tanpa CDN pihak ketiga) | `main.tsx` (@fontsource) |
| Token & gaya komponen dari satu sumber: `ui/design-system` | `ui/design-system/build-tokens.mjs` |

## Deployment kiosk (perangkat ruang rapat)

1. Build lalu sajikan `dist/` lewat HTTPS dari server internal (getUserMedia & Service Worker butuh HTTPS).
2. Chrome/Edge mode kiosk di tablet/laptop ruangan: `chromium --kiosk --app=https://mm.internal/recorder/`. Izinkan mikrofon untuk origin itu lewat kebijakan perangkat (managed policy `AudioCaptureAllowedUrls`).
3. Header yang disarankan di reverse proxy:

```
Content-Security-Policy: default-src 'self'; connect-src 'self' https://mm.internal; img-src 'self' data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; frame-ancestors 'none'
Permissions-Policy: microphone=(self), camera=(), geolocation=()
Referrer-Policy: no-referrer
```

## Belum dikerjakan (TODO berikutnya)

- [ ] **Pairing perangkat ruangan**: admin memasangkan tablet ↔ ruangan, token perangkat (rotasi, bisa dicabut). Sekarang `localStorage` placeholder.
- [ ] Event real-time dari Engine (WebSocket `recording.quality`, persetujuan masuk). Sekarang polling 3 detik.
- [ ] Antrean offline untuk bookmark. Sekarang dikirim langsung dan gagal diam-diam saat offline.
- [ ] Storybook komponen + uji visual
- [ ] Teks UI Bahasa Inggris untuk tamu asing (i18n sudah siap)

## Catatan keamanan dependency

`npm audit` (termasuk dependensi dev) → **0 kerentanan** (2 Des 2026, task T-w7ht): Vite 6.4.6 (esbuild 0.25) dan Vitest 4.1.12 (tanpa tinypool). Butuh **Node 20, 22, atau ≥24** (syarat Vitest 4).

`overrides` di `package.json` (sengaja, jangan dihapus tanpa `npm audit` ulang):
- `workbox-build` dan `workbox-window` **dikunci 7.3.0**, turun dari 7.4.1. Workbox 7.4.x membawa glob 11 (GHSA-3g3m-2fjr-6pw4) dan minimatch 10 (GHSA-g3hv-75wg-m249, GHSA-c859-jr93-m5j4), dan belum ada versi yang ditambal di kedua jalur itu. `vite-plugin-pwa` 0.21 meminta `^7.3.0`, jadi tanpa kunci ini `npm update` akan menaikkannya lagi. Mengunci `workbox-window` juga menyatukan `workbox-core` menjadi satu salinan di service worker.
- `serialize-javascript` `^7.1.3`: workbox-build 7.3 masih memakai `@rollup/plugin-terser` 0.4 dengan serialize-javascript 6 (advisory high). Plugin hanya memanggil `serialize(obj)`, dan API itu sama di v7. Hasil build PWA diperiksa: `dist/sw.js` terbentuk dan terminifikasi.
- **Hapus ketiganya** saat ada `vite-plugin-pwa`/`workbox-build` yang memakai plugin-terser ≥1.0 dan glob yang sudah ditambal; cek dengan `npm audit`.

Dev server tetap jangan diekspos ke jaringan.
