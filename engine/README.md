# engine/ — MindMinutes Engine (headless, on-prem)

> Status: **kerangka v0.1 jalan**. Hasil verifikasinya:
> - 46 tes lolos
> - terintegrasi dengan `ui/room-recorder` dan `ui/review-web`
> - smoke test dengan model lokal pada percakapan nyata: 2 pembicara terdeteksi, 86% segmen bernama benar, RTF 0,7 di CPU
>
> Kontrak ke UI: `docs/architecture/00-pemisahan-engine-dan-uiux.md`. Kebijakan AI: `docs/architecture/01-kebijakan-minimalisasi-ai.md`.

## Pipeline

```
consent gate (409) → ingest potongan audio terenkripsi → finish → job antre (tabel DB, tanpa Redis)
worker: decode (webm/opus|wav) → VAD (Silero/energi) → diarization (embedding-cluster) → identifikasi per cluster
        (vault: closed roster + consent voiceprint + threshold + margin) → ASR per giliran (bahasa dipaksa id)
        → RULE ENGINE: filter halusinasi · koreksi glosarium · saran nama dari sebutan · kandidat keputusan/tugas · tenggat
        → segments + candidates (status: suggested) → ready_for_review
retensi otomatis: audio > N hari & voiceprint tidak aktif 12 bulan → dihapus + tercatat di audit
```

Tidak ada LLM. `MM_LLM` selain `off` ditolak saat start (D-006).

## Menjalankan (dev)

```bash
cd engine && python3 -m venv .venv && .venv/bin/pip install -e ".[dev,audio,embed]"
```

```bash
.venv/bin/mm-engine seed-demo
```

```bash
.venv/bin/mm-engine pair-device --room room-merapi-3 --label "Tablet Merapi"
```

Token perangkat tampil **sekali**. Simpan di perangkat ruangan (`localStorage['mm.deviceToken']`).

```bash
.venv/bin/uvicorn mindminutes_engine.api:create_app --factory --port 8000
```

```bash
.venv/bin/mm-engine worker
```

Perekam ke engine ini: build `ui/room-recorder` dengan `VITE_ENGINE_URL=http://localhost:8000`. Origin dev perekam (5173/4173) dan web review (5174/4174) sudah ada di default `MM_CORS_ORIGINS`. Di luar itu, set `MM_CORS_ORIGINS` (dipisah koma).

Web review (notulis), dengan data contoh rapat yang siap di-review:

```bash
.venv/bin/mm-engine seed-demo --review-sample
```

```bash
.venv/bin/mm-engine issue-user-token --person u-rina
```

Token pengguna tampil **sekali**. Ini mode PoC; produksi memakai SSO/OIDC.

Pipeline dengan model sungguhan (semua lokal/offline):

```bash
.venv/bin/pip install -e ".[whisper,embed]"
```

```bash
MM_ASR=whisper MM_WESPEAKER_ONNX=/models/voxceleb_resnet34_LM.onnx .venv/bin/mm-engine worker
```

## Perintah CLI (`mm-engine`)

| Perintah | Fungsi |
|---|---|
| `init-db` / `seed-demo [--review-sample]` | Skema dev / data demo fiktif (+ rapat kemarin berstatus siap review) |
| `issue-user-token --person P` | Token pengguna web review (PoC, disimpan sebagai SHA-256). Produksi: SSO/OIDC. |
| `pair-device --room R` / `revoke-device ID` | Pairing & pencabutan token perangkat ruangan |
| `enroll-voiceprint --person P --audio f.wav` | Voiceprint dari audio bersih. **Ditolak tanpa consent voiceprint aktif.** |
| `delete-voiceprint --person P` | Hapus biometrik (hak subjek data) |
| `worker` / `run-once` | Proses job (loop / sekali) |
| `purge` | Jalankan retensi sekarang |
| `verify-audit` | Periksa rantai hash audit (deteksi perubahan/penghapusan) |
| `show MEETING` | Tampilkan transkrip & kandidat |

Produksi (PostgreSQL), dengan `MM_DATABASE_URL=postgresql+psycopg://…`:

```bash
alembic upgrade head
```

Vault memakai database terpisah (`MM_VAULT_DATABASE_URL`).

## Endpoint v1 (perangkat ruangan, `Authorization: Bearer <token>`)

| Metode & jalur | Fungsi | Aturan yang ditegakkan |
|---|---|---|
| `GET /v1/rooms/{room}/meetings?day=today` | Jadwal ruangan | Perangkat hanya untuk ruangannya (403) |
| `GET /v1/meetings/{id}`, `…/participants` | Rapat & status persetujuan per peserta | Penolak tidak dibedakan di UI bersama (dilakukan UI) |
| `PUT …/participants/{pid}/attendance` | Hadir/tidak | Tercatat di audit |
| `POST …/guests` | Tambah tamu | Tamu tidak pernah punya voiceprint |
| `POST …/participants/{pid}/consent-link` | Kode QR 6 karakter, berlaku 15 menit | — |
| `POST …/consents/verbal` (multipart) | Persetujuan lisan terekam | Klip bukti terenkripsi, terpisah dari rekaman. Versi notice harus cocok. |
| `POST /v1/meetings/{id}/recordings` | Mulai rekam | **409 `consent_missing`** bila ada peserta hadir yang belum setuju. Idempoten. |
| `PUT /v1/recordings/{rid}/chunks/{seq}` | Unggah potongan | Hanya `audio/*`, ≤5 MB, idempoten, disimpan AES-256-GCM |
| `POST /v1/recordings/{rid}/finish` | Selesai → job | Job menunggu sampai semua potongan lengkap |
| `POST/DELETE …/bookmarks` | Tombol Tandai | Idempoten (UUID client) |
| `PUT …/manual-notes` | Catatan Manual | Diproses aturan yang sama |
| `GET …/status`, `…/transcript`, `…/candidates` | Status & hasil untuk perangkat ruangan | Perangkat hanya untuk ruangannya |
| `GET/POST /s/{code}` (publik) | Halaman persetujuan tamu | Dua pilihan setara, CSP ketat, `no-store`, HTML di-escape |

## Endpoint v1 review (pengguna, `Authorization: Bearer mmu_…`)

Prefiks `/v1/review`. Dipakai `ui/review-web`. Aturan terbit dihitung server, bukan UI.

| Metode & jalur | Fungsi | Aturan yang ditegakkan |
|---|---|---|
| `GET /me`, `GET /meetings` | Identitas & rapat yang saya organisir (+ jumlah hal perlu dicek) | Token dicabut/salah → 401 |
| `GET /meetings/{id}`, `…/transcript`, `…/candidates` | Draf: rapat, peserta hadir, segmen, kandidat | **Hanya organizer** (403) |
| `PATCH /candidates/{id}` | Konfirmasi/abaikan, ubah kutipan, PIC, tenggat | Tugas tanpa PIC tidak bisa dikonfirmasi; PIC harus peserta hadir (422) |
| `POST /meetings/{id}/candidates` | Tambah keputusan/tugas manual | `origin = manual` |
| `POST /meetings/{id}/clusters/{c}/identity` | Beri nama sekali untuk seluruh cluster | **Tidak membuat/mengubah voiceprint** |
| `PATCH /segments/{id}` | Edit teks transkrip | Teks lama disimpan sebagai koreksi `manual` |
| `PUT /meetings/{id}/notes` | Catatan notulis | — |
| `GET …/publish-check`, `POST …/publish` | Cek & terbit | 409 `checks_failed`; snapshot berversi; rapat rahasia → audio dihapus saat terbit |
| `GET /meetings/{id}/minutes` | Notulen terbit | Organizer atau peserta hadir |
| `POST /segments/{id}/not-me` | Laporan "bukan saya" | Hanya orang yang diatribusikan |
| `GET /meetings/{id}/audio?start&end` | Potongan WAV ≤60 dtk | Hanya organizer, 410 bila sudah dihapus, **dicatat di audit** (`audio.played`) |

Semua endpoint yang mengubah draf mengembalikan 409 setelah rapat terbit.

## Keamanan & privasi yang sudah ada

- **Consent gate di engine**: rekaman ditolak (409) tanpa persetujuan semua peserta hadir (D-003, P2).
- **Audio & bukti terenkripsi at-rest**: AES-256-GCM, AAD = path, sehingga file tidak bisa ditukar antar rekaman. Kunci dari `MM_STORAGE_KEY`.
- **Vault biometrik terpisah**: database & kunci sendiri (`MM_VAULT_KEY`), vektor terenkripsi, tidak pernah keluar lewat API. Pencocokan hanya ke roster hadir + consent voiceprint, dengan threshold + **aturan margin** untuk suara mirip.
- **Token perangkat** disimpan sebagai SHA-256, bisa dicabut, dan dibatasi ke satu ruangan.
- **Audit append-only berantai hash** (`verify-audit` mendeteksi manipulasi).
- **Retensi otomatis** dengan bukti pemusnahan di audit.
- Kunci dev dibuat otomatis di `data/keys/`. **Produksi wajib** `MM_STORAGE_KEY` dan `MM_VAULT_KEY` dari secret manager/KMS.

## Konfigurasi utama (env `MM_*`)

| Variabel | Default | Catatan |
|---|---|---|
| `DATA_DIR` | `./data` | Audio terenkripsi, bukti, kunci dev |
| `DATABASE_URL` / `VAULT_DATABASE_URL` | SQLite di `DATA_DIR` | PostgreSQL di produksi, vault di instance terpisah |
| `ASR` | `fake` | `whisper` / `qwen` |
| `VAD` | `auto` | `silero` / `energy` |
| `ASR_GLOSSARY_HINT` | `0` | **Jangan diaktifkan tanpa uji**: hotwords glosarium terbukti memicu halusinasi istilah |
| `WESPEAKER_ONNX` | — | Path model embedding. Tanpa ini: semua "Pembicara n" (tidak menebak nama) |
| `IDENTIFY_THRESHOLD` / `IDENTIFY_MARGIN` | 0.60 / 0.08 | Kalibrasi ulang di PoC |
| `PUBLIC_BASE_URL` | `http://localhost:8000` | Untuk tautan QR tamu |
| `CORS_ORIGINS` | origin dev 5173/4173/5174/4174 | Dipisah koma. Produksi: hanya origin UI resmi. |
| `TIMEZONE` | `Asia/Jakarta` | Filter "rapat hari ini" |
| `LLM` | `off` | Satu-satunya nilai yang diterima (D-006) |

## Stack & lisensi

| Fungsi | Komponen | Lisensi |
|---|---|---|
| API | FastAPI, Pydantic, Uvicorn | MIT / BSD |
| Database & migrasi | SQLAlchemy 2, Alembic | MIT |
| Kripto | cryptography (AES-GCM) | Apache-2.0 / BSD |
| Tanggal | dateparser + aturan relatif Indonesia sendiri | BSD-3 |
| ASR | Qwen3-ASR-1.7B (utama) / Whisper large-v3-turbo via faster-whisper | Apache-2.0 / MIT |
| VAD | Silero (via faster-whisper) | MIT |
| Speaker embedding | WeSpeaker ResNet34-LM (onnxruntime) | CC BY 4.0 |
| Diarization produksi (TODO adapter) | pyannote community-1 / Nemotron 3 Diarization | CC BY 4.0 / OpenMDW |
| ~~DiariZen~~ | — | CC BY-NC (dilarang) |

## Belum dikerjakan (TODO)

- [ ] **Consent hold di engine**: saat peserta baru belum setuju di tengah rekaman, tolak/abaikan audio sejak titik itu. Client sudah menjeda. Engine baru mencatat di audit.
- [ ] Adapter diarization produksi (pyannote community-1 / Nemotron) + deteksi overlap. Baseline sekarang: embedding-cluster.
- [x] API review/publish/konfirmasi kandidat + ACL per rapat (`/v1/review`).
- [ ] Autentikasi pengguna SSO/OIDC menggantikan token PoC `mmu_` (+ rate limit login).
- [ ] Endpoint hak subjek data (akses, ekspor, koreksi, hapus, tarik persetujuan) + SLA.
- [x] Hapus audio rapat rahasia saat MoM terbit.
- [ ] Endpoint enrollment voiceprint lewat aplikasi pengguna.
- [ ] Event real-time (WebSocket) untuk perekam. Metrik Prometheus.
- [ ] Bobot model: unduh sekali + verifikasi checksum + `HF_HUB_OFFLINE=1` di produksi.
