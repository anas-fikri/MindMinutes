# engine/ — MindMinutes Engine (headless, on-prem)

> Status: **kerangka v0.1 jalan**. Hasil verifikasinya:
> - 126 tes lolos
> - terintegrasi dengan `ui/room-recorder` dan `ui/review-web` (masuk email, SSO, konsol Admin & DPO, lewat browser)
> - login SSO diuji end-to-end dengan **Keycloak 26.0.7** sungguhan dan IdP tiruan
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

Web review (notulis & "Privasi Saya"), dengan data contoh rapat yang siap di-review:

```bash
.venv/bin/mm-engine seed-demo --review-sample
```

Login dev dengan **IdP tiruan** (tanpa kata sandi, hanya 127.0.0.1, jangan untuk produksi):

```bash
.venv/bin/python devtools/dev_idp.py --port 8090 --redirect http://localhost:5174/auth/callback
```

```bash
MM_OIDC_ISSUER=http://localhost:8090 MM_OIDC_CLIENT_ID=mindminutes-web MM_OIDC_CLIENT_SECRET=dev-secret .venv/bin/uvicorn mindminutes_engine.api:create_app --factory --port 8000
```

Atau dengan **Keycloak** lokal (realm, client, dan pengguna demo dibuat skrip; hanya mau jalan ke localhost):

```bash
KC_BOOTSTRAP_ADMIN_USERNAME=admin KC_BOOTSTRAP_ADMIN_PASSWORD=… keycloak-26.0.7/bin/kc.sh start-dev --http-host=127.0.0.1 --http-port=8180
```

```bash
.venv/bin/python devtools/keycloak_dev_realm.py --url http://localhost:8180 --admin-password …
```

Lalu engine dengan `MM_OIDC_ISSUER=http://localhost:8180/realms/mindminutes` dan client secret yang dicetak skrip.

SSO bersifat **opsional**. Tanpa `MM_OIDC_ISSUER`, pengguna masuk dengan email kantor (bagian berikut).

## Masuk/daftar dengan email kantor (D-009, jalur utama)

```bash
.venv/bin/mm-engine allow-domain kantor.co.id
```

```bash
.venv/bin/mm-engine grant-role --person u-rina --role admin
```

```bash
.venv/bin/mm-engine grant-role --person u-sari --role dpo
```

Selanjutnya domain, kebijakan pendaftaran, dan peran diatur dari **konsol Admin**. Data demo sudah mengizinkan domain fiktif `mindminutes.example`. Email dev ditulis ke `DATA_DIR/outbox/*.eml` (`MM_MAIL=file`); produksi memakai SMTP perusahaan (`MM_MAIL=smtp`).

| Endpoint (semua POST wajib `X-Requested-With: mindminutes` + `Origin` dari `MM_WEB_ORIGINS`) | Fungsi |
|---|---|
| `POST /auth/register/start` `{email}` | Kirim kode 6 digit. 422 `domain_not_allowed` bila domain tidak diizinkan; selain itu **selalu 202** dengan pesan yang sama |
| `POST /auth/register/complete` `{email, code, displayName, password}` | Buat akun (atau ikat ke orang yang sudah ada di direktori) → cookie sesi |
| `POST /auth/login` `{email, password}` | 401 `bad_credentials` (satu pesan untuk semua sebab), 429 `locked` |
| `POST /auth/password/forgot` · `/reset` | Kode reset → sandi baru → **semua sesi dicabut** |
| `GET /auth/config` | `{password, registration, domains, oidc, userTokens}` untuk layar masuk |
| `GET /auth/session` | `{idleExpiresAt, absoluteExpiresAt, idleMinutes}` sesi cookie. **Tidak memperpanjang sesi** (polling tidak menahan sesi hidup). 401 `session_expired` / `no_session` |
| `POST /auth/session/extend` | "Tetap masuk": atur ulang batas idle (CSRF wajib). Batas absolut tidak bisa diperpanjang |

| Kontrol | Implementasi |
|---|---|
| Batas domain | Dicocokkan **persis** (`kantor.co.id` ≠ `cabang.kantor.co.id` ≠ `kantor.co.id.evil.com`). Diterapkan saat daftar **dan** saat masuk (domain dicabut → akunnya tidak bisa masuk). |
| Bukti kepemilikan email | Kode 6 digit, HMAC di DB, 15 menit, maks 5 percobaan, maks 3 kode/15 menit/email (anti bom email) |
| Kata sandi | scrypt N=2^17, r=8, p=1 (OWASP), garam unik; ≥10 karakter, tolak sandi umum & yang memuat nama email (NIST SP 800-63B). Sandi lemah dicek **sebelum** kode dipakai. |
| Anti-enumerasi | Respons daftar/lupa sandi sama untuk email terdaftar/tidak; masuk gagal = satu pesan; akun tak ada tetap menjalankan scrypt (waktu sama). Alasan lain (nonaktif, domain dicabut) hanya disebut setelah sandi benar. |
| Brute force | Kunci akun 15 menit setelah 5 gagal (`auth.locked` di audit). Pembatasan per-IP: tugas reverse proxy. |
| Login-CSRF | Header + Origin wajib di semua POST `/auth/*` |
| Audit | `auth.registered`, `auth.login(_failed)`, `auth.locked`, `auth.password_reset`, `auth.code_sent` (email disimpan sebagai hash, bukan teks) |

## Login pengguna: SSO/OIDC (D-008, opsional)

Pola **BFF**: engine menukar kode di sisi server, browser hanya memegang cookie sesi. Token IdP tidak pernah sampai ke browser.

```
browser → GET /auth/login → IdP (Authorization Code + PKCE S256 + state + nonce)
        → GET /auth/callback → validasi ID token → cocokkan akun → cookie __Host-mm_session → kembali ke aplikasi
```

| Kontrol | Implementasi |
|---|---|
| Validasi ID token | Tanda tangan via JWKS (hanya algoritma asimetris; `none`/HS* ditolak), `iss`, `aud`, `azp`, `exp`/`iat` (toleransi 60 dtk), `nonce`. Issuer di metadata harus sama persis (anti mix-up). Rotasi kunci: JWKS dimuat ulang bila `kid` tidak dikenal. |
| Login-CSRF & replay | `state` diikat ke cookie transaksi (10 menit, sekali pakai), PKCE wajib |
| Pemetaan akun | `(iss, sub)` → Person. Login pertama diikat lewat **email terverifikasi** yang sudah ada di direktori. **Tanpa auto-provisioning.** Person yang sudah terikat tidak bisa diambil alih akun lain lewat email yang sama. |
| Sesi | ID 256-bit di cookie `__Host-`, HttpOnly, Secure, SameSite=Strict. DB hanya menyimpan SHA-256-nya. Idle 60 menit, absolut 10 jam. Karyawan dinonaktifkan → sesi langsung tidak berlaku. |
| CSRF | Request yang mengubah data dengan cookie wajib membawa `X-Requested-With: mindminutes` **dan** `Origin` dari `MM_WEB_ORIGINS` |
| Open redirect / host injection | `return_to` hanya path relatif. `redirect_uri` hanya dari `MM_WEB_ORIGINS`, bukan dari header mentah. |
| Logout | Sesi dicabut di engine + RP-Initiated Logout ke IdP dengan `id_token_hint`, sehingga sesi SSO di IdP ikut berakhir **tanpa halaman konfirmasi**. ID token disimpan per sesi **terenkripsi** (AES-256-GCM, kunci `MM_SESSION_KEY`), hanya untuk keperluan ini, dan dihapus begitu dipakai atau saat sesi dicabut. |
| Audit | `auth.login`, `auth.login_failed` (alasan saja, tanpa email), `auth.logout`, `auth.identity_bound` |

**Wajib di produksi:** UI dan API satu origin lewat reverse proxy. Contoh Caddy (Apache-2.0, gratis). Ini **contoh, belum diuji di lingkungan ini**; uji dulu sebelum dipakai:

```
notulen.perusahaan.co.id {
	@api path /v1/review/* /v1/privacy/* /auth/*
	reverse_proxy @api 127.0.0.1:8000
	root * /srv/mindminutes/review-web/dist
	try_files {path} /index.html
	file_server
	header {
		Strict-Transport-Security "max-age=31536000"
		Content-Security-Policy "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
	}
}
```

Daftarkan di IdP: client `confidential`, redirect URI `https://notulen.perusahaan.co.id/auth/callback`, post-logout redirect `https://notulen.perusahaan.co.id/`, scope `openid profile email`. API perangkat ruangan (`/v1/rooms`, `/v1/meetings`, `/v1/recordings`) **tidak** perlu diekspos di host ini.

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
| `migrate` | Produksi: `alembic upgrade head` (DB utama) + skema vault; idempoten, dijalankan setiap deploy (`deploy/`) |
| `issue-user-token --person P` | Token pengguna PoC (SHA-256). Hanya berlaku bila `MM_ALLOW_USER_TOKENS=1` (default mati). |
| `grant-role` / `revoke-role --person P --role admin\|dpo` | Bootstrap peran (selanjutnya lewat konsol Admin). `P` = id orang atau email |
| `allow-domain D` / `disallow-domain D` | Domain email yang boleh daftar/masuk |
| `set-registration open\|directory\|off` | Kebijakan pendaftaran |
| `set-email --person P --email E` | Email direktori untuk mengikat akun SSO pertama kali |
| `unbind-sso --person P` | Lepas ikatan akun SSO + cabut sesinya (mis. akun IdP diganti) |
| `deactivate --person P [--force]` / `activate --person P` | Nonaktifkan (cabut sesi) atau aktifkan kembali akun (id atau email) tanpa web, seperti konsol Admin; tercatat `person.deactivated`/`person.activated`. Admin aktif terakhir ditolak (exit 3) kecuali `--force` |
| `revoke-sessions --person P\|--all` | Cabut semua sesi web seseorang (id atau email) atau semua orang; tercatat di audit (insiden/offboarding) |
| `finish-recording --recording R` | Selesaikan rekaman macet (tablet tak bisa mengirim sinyal selesai) dengan potongan yang sudah diterima; tercatat `recording.finished` oleh `admin:cli`. Ditolak (exit 3) bila urutan potongan bolong atau kosong |
| `dsr-list [--all]` / `dsr-resolve ID --status S --note N` | Antrean permintaan hak subjek data + tenggat SLA (sementara, sebelum konsol DPO) |
| `pair-device --room R` / `revoke-device ID` | Pairing & pencabutan token perangkat ruangan |
| `enroll-voiceprint --person P --audio f.wav` | Voiceprint dari audio bersih. **Ditolak tanpa consent voiceprint aktif.** |
| `delete-voiceprint --person P` | Hapus biometrik (hak subjek data) |
| `worker` / `run-once` | Proses job (loop / sekali) |
| `purge` | Jalankan retensi sekarang |
| `verify-audit` | Periksa rantai hash audit (deteksi perubahan/penghapusan) |
| `verify-keys` | Setelah restore: pastikan `MM_STORAGE_KEY`/`MM_VAULT_KEY` membuka audio & sidik suara yang ada (exit 1 bila tidak) |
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
| `POST /v1/meetings/{id}/recordings` | Mulai rekam | **409 `consent_missing`** bila ada peserta hadir yang belum setuju. Idempoten: rekaman aktif yang sama dikembalikan dengan `nextSeq` (seq berikutnya), perekam melanjutkan dari situ. |
| `PUT /v1/recordings/{rid}/chunks/{seq}` | Unggah potongan | Hanya `audio/*`, ≤5 MB, idempoten, disimpan AES-256-GCM |
| `POST /v1/recordings/{rid}/finish` | Selesai → job | Job menunggu sampai semua potongan lengkap. Idempoten: ulangan dengan total sama tetap 202 tanpa job ganda; total lain 409 |
| `POST/DELETE …/bookmarks` | Tombol Tandai | Idempoten (UUID client) |
| `PUT …/manual-notes` | Catatan Manual | Diproses aturan yang sama |
| `GET …/status`, `…/transcript`, `…/candidates` | Status & hasil untuk perangkat ruangan | Perangkat hanya untuk ruangannya |
| `GET/POST /s/{code}` (publik) | Halaman persetujuan tamu | Dua pilihan setara, CSP ketat, `no-store`, HTML di-escape |

## Endpoint v1 review (pengguna: sesi dari masuk email/SSO)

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
| `GET …/publish-check`, `POST …/publish` `{correctionNote?}` | Cek & terbit | 409 `checks_failed`; snapshot berversi; rapat rahasia → audio dihapus saat terbit. Versi 2 dst. wajib `correctionNote` ≥10 karakter (422 `correction_note_required`), disimpan di snapshot & audit |
| `POST …/reopen` | Organizer membuka lagi notulen terbit untuk koreksi | 409 `not_published`; audit `minutes.reopened`; peserta tetap melihat versi terbit terakhir sampai versi koreksi terbit |
| `GET …/minutes/export?format=pdf\|docx&version=N` | Unduh notulen dari snapshot (PDF arsip, DOCX bisa diedit) | Organizer + peserta; audit `minutes.exported` (tampil di riwayat akses peserta); `Cache-Control: no-store` |
| `GET …/minutes?version=N`, `GET …/minutes/versions` | Notulen (terbaru atau versi tertentu) & riwayat versi + catatan koreksi | Organizer + peserta; `canReopen` untuk organizer saat notulen terbit |
| `GET /meetings/{id}/minutes` | Notulen terbit | Organizer atau peserta hadir |
| `POST /segments/{id}/not-me` | Laporan "bukan saya" | Hanya orang yang diatribusikan |
| `GET /meetings/{id}/audio?start&end` | Potongan WAV ≤60 dtk | Hanya organizer, 410 bila sudah dihapus, **dicatat di audit** (`audio.played`) |

Semua endpoint yang mengubah draf mengembalikan 409 setelah rapat terbit.

## Endpoint v1 Privasi Saya (pengguna, sesi)

Prefiks `/v1/privacy`. Hak subjek data swalayan (UU PDP); pemetaan pasal ada di docstring `api/privacy.py`.

| Metode & jalur | Fungsi | Aturan |
|---|---|---|
| `GET /v1/privacy` | Ringkasan: persetujuan, sidik suara, rapat saya, permintaan | Hanya data pemohon |
| `GET /meetings/{id}/segments` | Ucapan atas nama saya | Ucapan orang lain tidak pernah dikembalikan |
| `POST /consents/{purpose}/withdraw` · `/grant` | Tarik/beri persetujuan standing (`recording`, `voiceprint`, `local_ai_summary`) | Append-only. Rekaman: kembali "pending" (ditanya per rapat). Sidik suara: vektor **langsung dihapus**; memberi lagi hanya lewat wizard rekam (422). |
| `POST /voiceprint/pause` · `/resume` · `DELETE /voiceprint` | Jeda identifikasi (vektor tetap) / hapus permanen | Pipeline & perekam langsung mengecualikan yang dijeda |
| `GET /consents/{id}/receipt` | Tanda terima persetujuan (JSON) | Hanya milik sendiri (404) |
| `GET /export` | Salinan data saya (JSON) | Tanpa vektor biometrik (O-006). Dicatat di audit. |
| `POST /requests` | Permintaan ke DPO: koreksi/hapus/batasi/keberatan/lainnya | Tenggat = dibuat + `MM_DSR_SLA_HOURS` (default 72) |
| `POST /voiceprint/enroll` (multipart: `audio`, `ambient`, `consent=granted`, `noticeVersion`) | Wizard sidik suara | Persetujuan dicatat **sebelum** audio diproses; versi notice harus terkini (409). Audio diproses di memori lalu dibuang. Pemeriksa kualitas (`voiceprint_quality.py`, dikalibrasi di `docs/engine/02` bagian F) → 422 dengan alasan + metrik. Tolak suara yang mirip sidik suara orang lain (≥0,75) tanpa menyebut siapa. Maks 5 percobaan/jam. 503 bila `MM_WESPEAKER_ONNX` tidak ada. |
| `GET /access-log` | Riwayat akses data saya dari audit | Audio rapat yang saya hadiri, nama/edit ucapan saya, login, perubahan persetujuan |

## Endpoint v1 konsol Admin & DPO (D-010)

| Prefiks | Peran | Isi |
|---|---|---|
| `/v1/admin` | `admin` | `users` (cari, tambah ke direktori, aktif/nonaktif + cabut sesi, peran dengan **pengaman admin terakhir**), `domains`, `settings/registration`, `rooms`, `devices` (pairing → token **sekali tampil**, cabut), `glossary`, `retention` (baca saja) |
| `/v1/dpo` | `dpo` | `summary` (terlambat, ≤24 jam, menunggu, diproses), `requests` (SLA dihitung server; Selesai/Tolak **wajib jawaban** untuk pemohon; status akhir terkunci), `audit` (paginasi kursor, filter aksi/prefiks), `audit/actions`, `audit/verify` |

**Pemisahan tugas:** admin mendapat 403 di `/v1/dpo/*` (tidak membaca audit maupun isi DSR); DPO mendapat 403 di `/v1/admin/*`. Tidak ada endpoint yang mengubah atau menghapus log audit.

## Operasional

`GET /healthz` (healthcheck container) dan `GET /metrics` (Prometheus, format teks 0.0.4, tanpa dependensi). Keduanya hanya untuk jaringan internal; Caddy menolak keduanya dari luar. Label metrik hanya nilai tetap (metode, template rute, kode status, status job): tidak ada id, email, atau nama. Metrik: `mm_up`, `mm_jobs{status}`, umur job antre/berjalan tertua, `mm_dsr_open`/`mm_dsr_overdue`, ruang disk volume data, `mm_worker_heartbeat_age_seconds` (thread worker menyentuh `DATA_DIR/worker.heartbeat` tiap 15 detik), `mm_backup_last_age_seconds` (`deploy/backup.sh` menyentuh `DATA_DIR/backup.last`), counter dan histogram HTTP. Dasbor dan alert: `deploy/README.md`.

Antrean job memakai lease: klaim memberi `lease_until` (120 detik) dan token; thread perpanjangan per job (bagian dari `run_one`, jadi `worker` maupun `run-once` terlindungi) memperpanjangnya tiap 15 detik. Denyut worker tidak menyentuh DB. Worker yang mati (crash, restart, kehabisan memori) berhenti memperpanjang, sehingga job `running`-nya diambil ulang worker berikutnya; hasil worker yang kehilangan lease dibatalkan (token tidak cocok). Job yang terus menjatuhkan worker berhenti di 6 percobaan menjadi `failed`. `updated_at` job berjalan = waktu klaim (tidak ikut diperpanjang), jadi alert job macet tetap menangkap worker yang hidup tapi hang.

## Keamanan & privasi yang sudah ada

- **Consent gate di engine**: rekaman ditolak (409) tanpa persetujuan semua peserta hadir (D-003, P2).
- **Audio & bukti terenkripsi at-rest**: AES-256-GCM, AAD = path, sehingga file tidak bisa ditukar antar rekaman. Kunci dari `MM_STORAGE_KEY`.
- **Vault biometrik terpisah**: database & kunci sendiri (`MM_VAULT_KEY`), vektor terenkripsi, tidak pernah keluar lewat API. Pencocokan hanya ke roster hadir + consent voiceprint, dengan threshold + **aturan margin** untuk suara mirip.
- **Token perangkat** disimpan sebagai SHA-256, bisa dicabut, dan dibatasi ke satu ruangan.
- **Login SSO/OIDC (BFF)**: token IdP tidak pernah ke browser; sesi cookie `__Host-` HttpOnly/Strict, ID sesi disimpan sebagai SHA-256, CSRF dicek di setiap request tulis.
- **Masuk dengan email + batasan domain**: scrypt, kode verifikasi, anti-enumerasi, kunci akun; pendaftaran bisa dibuka/dibatasi/ditutup admin.
- **Peran & pemisahan tugas**: admin vs DPO ditegakkan per endpoint.
- **Hak subjek data swalayan** ("Privasi Saya"): tarik persetujuan & hapus sidik suara berlaku seketika; permintaan lain masuk antrean DPO dengan tenggat SLA.
- **Audit append-only berantai hash** (`verify-audit` mendeteksi manipulasi).
- **Retensi otomatis** dengan bukti pemusnahan di audit.
- Kunci dev dibuat otomatis di `data/keys/`. **Produksi wajib** `MM_STORAGE_KEY`, `MM_VAULT_KEY`, dan `MM_SESSION_KEY` dari secret manager/KMS.

## Konfigurasi utama (env `MM_*`)

| Variabel | Default | Catatan |
|---|---|---|
| `DATA_DIR` | `./data` | Audio terenkripsi, bukti, kunci dev |
| `DATABASE_URL` / `VAULT_DATABASE_URL` | SQLite di `DATA_DIR` | PostgreSQL di produksi, vault di instance terpisah |
| `ASR` | `fake` | `whisper` / `qwen` |
| `VAD` | `auto` | `silero` / `energy` |
| `ASR_GLOSSARY_HINT` | `0` | **Jangan diaktifkan tanpa uji**: hotwords glosarium terbukti memicu halusinasi istilah |
| `WESPEAKER_ONNX` | — | Path model embedding. Tanpa ini: semua "Pembicara n" (tidak menebak nama) dan wizard sidik suara tidak tersedia (UI menyembunyikan tombolnya) |
| `IDENTIFY_THRESHOLD` / `IDENTIFY_MARGIN` | 0.60 / 0.08 | Kalibrasi ulang di PoC |
| `PUBLIC_BASE_URL` | `http://localhost:8000` | Untuk tautan QR tamu |
| `CORS_ORIGINS` | origin dev 5173/4173/5174/4174 | Dipisah koma. Untuk perekam (token perangkat). Web review tidak butuh CORS (satu origin). |
| `OIDC_ISSUER` / `OIDC_CLIENT_ID` / `OIDC_CLIENT_SECRET` | — | Kosong = SSO mati (dev). Secret kosong = public client (tetap PKCE). |
| `OIDC_SCOPES` / `OIDC_EMAIL_CLAIM` / `OIDC_REQUIRE_EMAIL_VERIFIED` | `openid profile email` / `email` / `1` | Entra ID tanpa klaim `email`: pakai `preferred_username` dan pertimbangkan `REQUIRE_EMAIL_VERIFIED=0` setelah dinilai risikonya |
| `WEB_ORIGINS` | `http://localhost:5174,http://localhost:4174` | Origin aplikasi web: sumber `redirect_uri` & cek CSRF |
| `SESSION_IDLE_MINUTES` / `SESSION_MAX_HOURS` | 60 / 10 | Batas sesi |
| `COOKIE_SECURE` | `1` | Jangan dimatikan di produksi. Chromium menerima cookie Secure di `http://localhost`. |
| `ALLOW_USER_TOKENS` | `0` | Token PoC `mmu_`; nyalakan hanya untuk dev/otomasi |
| `ALLOWED_EMAIL_DOMAINS` | — | Nilai awal daftar domain (dipisah koma), dipakai sekali bila tabel domain kosong. Selanjutnya lewat konsol Admin. |
| `REGISTRATION` | `open` | Nilai awal kebijakan pendaftaran: `open` / `directory` / `off` |
| `MAIL` | `file` | `file` (dev: `DATA_DIR/outbox`) / `smtp` |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` / `SMTP_TLS` / `MAIL_FROM` | — / 587 / — / — / `starttls` / — | Server email perusahaan (D-012). `ssl` = TLS langsung (port 465), `starttls` = port 587 |
| `SCRYPT_LOG_N` | 17 | Biaya scrypt; parameter ikut tersimpan di hash, jadi bisa dinaikkan tanpa memutus hash lama |
| `SESSION_KEY` | dibuat di `data/keys/` (dev) | Kunci AES-256 (base64) untuk ID token per sesi. **Produksi wajib** dari secret manager. |
| `DSR_SLA_HOURS` | 72 | UU PDP: 3×24 jam |
| `TIMEZONE` | `Asia/Jakarta` | Filter "rapat hari ini"; zona waktu di ekspor notulen |
| `REQUIRE_KEYS` | `0` | `1` = `MM_SESSION_KEY`, `MM_STORAGE_KEY`, `MM_VAULT_KEY` wajib dari env; API/worker gagal start bila kosong (default di image `deploy/`). `0` = dev: kunci dibuat di `DATA_DIR/keys` |
| `PDF_FONT` | kosong | Path `.ttf` untuk ekspor PDF dengan Unicode penuh. Kosong: Helvetica bawaan (karakter di luar WinAnsi, mis. emoji, jadi "?") |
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
- [x] Autentikasi pengguna SSO/OIDC (BFF + sesi cookie).
- [x] Uji end-to-end dengan Keycloak 26.0.7 (login form asli, klaim `email_verified`, logout dengan `id_token_hint` kedaluwarsa).
- [ ] Uji dengan IdP perusahaan yang dipilih (O-005), mis. Entra ID: klaim email bisa berbeda (`preferred_username`).
- [ ] OIDC Back-Channel Logout (sesi engine ikut berakhir saat akun dinonaktifkan di IdP). Sekarang: `revoke-sessions` + nonaktifkan Person.
- [x] Endpoint hak subjek data swalayan (akses, ekspor, tarik persetujuan, jeda/hapus voiceprint, permintaan DPO + SLA, riwayat akses).
- [x] Konsol DPO (antrean DSR + SLA, audit + verifikasi) dan konsol Admin (pengguna, peran, domain, perangkat, glosarium).
- [ ] Notifikasi email ke DPO saat permintaan mendekati tenggat; ke pemohon saat dijawab.
- [ ] Kirim email lewat antrean job (sekarang sinkron di dalam request).
- [ ] Ganti kata sandi saat sudah masuk; MFA (TOTP) untuk peran admin & DPO.
- [ ] Rate limit per-IP untuk `/auth/*` di reverse proxy (kunci per-akun sudah ada).
- [x] Hapus audio rapat rahasia saat MoM terbit.
- [x] Pendaftaran sidik suara lewat aplikasi (wizard + pemeriksa kualitas terkalibrasi).
- [ ] Kalibrasi ulang ambang kualitas enrollment dengan rekaman kantor sungguhan (laptop, headset, ruang rapat).
- [ ] Event real-time (WebSocket) untuk perekam. Metrik Prometheus.
- [ ] Bobot model: unduh sekali + verifikasi checksum + `HF_HUB_OFFLINE=1` di produksi.
