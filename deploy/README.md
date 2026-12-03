# deploy/: stack pilot MindMinutes (satu server on-premise)

Docker Compose untuk satu server kantor (D-011). Semua komponen gratis/terbuka; data tidak keluar jaringan kantor.

| Layanan | Isi | Terbuka ke jaringan |
|---|---|---|
| `web` | Caddy (Apache-2.0): menyajikan review-web dan perekam, TLS, header keamanan, meneruskan API ke engine | 80/443 |
| `engine` | API FastAPI (user non-root, filesystem read-only) | tidak |
| `worker` | Pipeline rapat + retensi otomatis | tidak |
| `migrate` | `mm-engine migrate` sekali per deploy (alembic + skema vault), lalu berhenti | tidak |
| `db` | PostgreSQL 17: database `mm` (data rapat) dan `mm_vault` (sidik suara) dengan role terpisah, bukan superuser | tidak |

Dua host, masing-masing satu origin: **web** (`MM_WEB_HOST`: review, Privasi Saya, Admin, DPO) dan **perekam** (`MM_RECORDER_HOST`: tablet ruang rapat + halaman persetujuan tamu dari QR). Tiap host hanya meneruskan API yang dipakai aplikasinya; path API lain dijawab 404.

## Pasang pertama kali

Butuh: Docker Engine + Compose v2, DNS internal untuk dua host, SMTP kantor (kode masuk/daftar).

```bash
cd deploy
```

```bash
./gen-secrets.sh
```

Skrip membuat dua berkas berizin 600: `.env` (setelan + kunci aplikasi, dibaca engine/worker) dan `db.env` (kata sandi superuser Postgres, hanya untuk layanan `db`; jangan disalin ke `.env`). Keduanya di-gitignore.

Isi `.env`: `MM_WEB_HOST`, `MM_RECORDER_HOST`, `MM_ALLOWED_EMAIL_DOMAINS`, `MM_SMTP_*`. **Cadangkan `MM_*_KEY` terpisah dari backup data** (lemari besi/password manager tim): tanpa kunci, audio dan sidik suara terenkripsi tidak bisa dibaca.

```bash
docker compose up -d --build
```

```bash
./smoke.sh
```

`smoke.sh` memeriksa: kedua host tersaji lewat HTTPS, header keamanan ada (HSTS, CSP, nosniff, Permissions-Policy, Referrer-Policy, tanpa `Server`), API sampai ke engine, API host lain ditolak, engine bukan root, port engine/DB tidak terbuka, rantai audit utuh.

**TLS.** `MM_TLS=internal` memakai CA lokal Caddy. Pasang root CA-nya di laptop dan tablet kantor (tanpa itu peringatan sertifikat muncul dan service worker perekam tidak terpasang):

```bash
docker compose cp web:/data/caddy/pki/authorities/local/root.crt ./mindminutes-root.crt
```

Punya sertifikat kantor: taruh di server, mount ke `web` (mis. `- /etc/mindminutes/certs:/certs:ro`), lalu `MM_TLS=/certs/fullchain.pem /certs/privkey.pem`.

**Admin pertama** (selanjutnya lewat konsol Admin): calon admin mendaftar di `https://MM_WEB_HOST` dengan email kantor, lalu:

```bash
docker compose exec engine mm-engine grant-role --person admin@kantor.co.id --role admin
```

DPO dengan cara yang sama (`--role dpo`), sebaiknya orang yang berbeda (pemisahan tugas, D-010).

**Tablet ruang rapat:** admin memasangkan perangkat di konsol Admin → Perangkat ruangan (token tampil sekali), lalu buka `https://MM_RECORDER_HOST` di tablet. Satu build perekam melayani satu ruang (`MM_ROOM_ID`).

## Upgrade

```bash
git pull && docker compose up -d --build
```

**Dari instalasi sebelum `db.env` ada** (`.env` masih berisi `MM_DB_ADMIN_PASSWORD`): pindahkan nilainya ke `db.env` sebagai `POSTGRES_PASSWORD=` lalu hapus barisnya dari `.env`, sebelum `up`. Pakai nilai yang sama: Postgres menyimpan kata sandi superuser di volume saat init pertama, jadi mengganti nilai di berkas tidak berpengaruh. `gen-secrets.sh` menolak jalan bila `.env` sudah ada.

```bash
[ ! -e db.env ] && v=$(grep '^MM_DB_ADMIN_PASSWORD=' .env) && (umask 077; printf 'POSTGRES_PASSWORD=%s\n' "${v#*=}" > db.env) && sed -i '/^MM_DB_ADMIN_PASSWORD=/d' .env
```

`migrate` berjalan sebelum `engine`/`worker`; bila gagal, layanan lama tidak diganti. Jalankan `./smoke.sh` sesudahnya. Rollback: checkout versi sebelumnya lalu `up -d --build` (migrasi yang sudah jalan perlu `alembic downgrade` manual; lihat catatan tiap migrasi).

## Catatan

- **Transkripsi nyata:** build engine dengan `MM_ENGINE_EXTRAS=postgres,audio,whisper,embed`, mount model ke worker (mis. `- /srv/models:/models:ro`), isi `MM_ASR=whisper` dan `MM_WESPEAKER_ONNX=/models/…`. Default pilot `MM_ASR=fake` hanya untuk uji alur.
- **Build di balik proxy dengan TLS inspection:** `MM_BUILD_CA=/path/ca.crt` (dipasang sebagai build secret, tidak tertanam di image).
- **Kunci:** image memakai `MM_REQUIRE_KEYS=1`, jadi engine/worker menolak start bila `MM_*_KEY` kosong (kunci tidak dibuat diam-diam di volume data).
- Backup/restore dan monitoring: lihat bagian berikutnya setelah tersedia.
