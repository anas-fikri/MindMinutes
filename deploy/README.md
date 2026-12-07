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

Butuh: Docker Engine + Compose v2, DNS internal untuk dua host, SMTP kantor (kode masuk/daftar). Menyiapkan server (CT Proxmox, firewall, DNS, root CA di perangkat, `.env` kantor): [`PROXMOX-LXC.md`](PROXMOX-LXC.md).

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

## Backup & restore

Backup harian, terenkripsi ke **kunci publik** age: server hanya bisa membuat backup, tidak bisa membacanya. Kunci privat disimpan offline (lemari besi/password manager tim), terpisah dari server dan dari backup.

| Isi | Berkas |
|---|---|
| DB utama (rapat, transkrip, notulen, akun, audit) | `mm.dump.age` |
| Vault biometrik (vektor sudah terenkripsi `MM_VAULT_KEY`) | `mm_vault.dump.age` |
| Audio rekaman (terenkripsi `MM_STORAGE_KEY`), outbox | `data.tar.age` |
| Sertifikat + CA internal Caddy (tablet tidak perlu pasang root CA lagi) | `caddy.tar.age` |

**Tidak** termasuk `.env` dan `db.env`. Cadangkan keduanya terpisah: restore dengan `MM_*_KEY` lain = audio dan sidik suara hilang permanen (`restore.sh` mendeteksi ini lewat `mm-engine verify-keys`).

Siapkan sekali. Di laptop admin, bukan di server:

```bash
age-keygen -o mindminutes-backup.key
```

Salin baris `# public key: age1...` (tanpa `# public key: `) ke `deploy/backup.recipients` di server. Bisa beberapa baris (beberapa pemegang kunci). Di server: `apt install age`.

```bash
./backup.sh
```

Hasil: `backups/mm-<waktu UTC>/` (izin 700). `MM_BACKUP_DIR` mengganti lokasi, `MM_BACKUP_KEEP` (default 14) jumlah yang disimpan. Jadwal harian via cron root:

```cron
17 1 * * * cd /opt/mindminutes/deploy && ./backup.sh >> /var/log/mindminutes-backup.log 2>&1
```

**3-2-1:** salin `backups/` ke tempat kedua di luar server (NAS kantor, `rsync -a backups/ nas:/mindminutes/`), dan satu salinan offline/immutable mingguan. Backup hanya di disk server yang sama bukan backup.

Restore (menimpa SEMUA data; stack dihentikan sementara):

```bash
./restore.sh backups/mm-20261203T010000Z /media/usb/mindminutes-backup.key --yes
```

Urutan skrip. Sebelum ada yang dihapus: checksum, `SHA256SUMS.mac` (HMAC dengan kunci turunan `MM_STORAGE_KEY`+`MM_VAULT_KEY`: menolak backup yang diubah, mis. di NAS, dan `.env` berkunci lain), revisi skema dikenal image ini, kunci privat age. Lalu hentikan engine/worker/web → buat ulang DB `mm` dan `mm_vault` (pg_restore sebagai role pemilik, bukan superuser) → job `running` dikembalikan ke antrean → pulihkan volume → `verify-keys` (engine/worker belum hidup) → `up` engine/worker (migrate meng-upgrade backup versi lama) → `verify-audit`. `web` sengaja dibiarkan mati: restore menghidupkan lagi tablet, sesi, akun, dan peran yang dicabut sesudah backup. Terapkan ulang pencabutan itu (`RUNBOOK.md` → Restore), lalu `docker compose up -d --wait web`, `./smoke.sh`, dan coba masuk sebagai admin. Server baru: salin repo, `.env`, `db.env`, `docker compose build`, lalu restore.

**RPO** 24 jam (backup harian; perketat dengan cron lebih sering). **RTO** terukur di drill pilot: restore 51 detik untuk data uji, ditambah waktu build image di server baru dan ukuran audio. **Drill restore bulanan** di server cadangan/VM: restore backup terbaru, `./smoke.sh`, masuk admin, buka satu rapat lama. Catat hasilnya.

## Monitoring

Opsional, profil `monitoring`: Prometheus men-scrape `engine:8000/metrics` di jaringan internal; Grafana memegang dasbor dan alert email (SMTP di `.env`, tanpa Alertmanager). `/metrics` tidak diteruskan Caddy (404 dari luar) dan tidak berisi data pribadi.

```bash
docker compose --profile monitoring up -d
```

Grafana hanya di `127.0.0.1:3000`. Dari laptop: `ssh -L 3000:127.0.0.1:3000 admin@server`, lalu buka `http://localhost:3000`, masuk `admin` dengan isi `grafana-admin.pass`. Kata sandi itu hanya dipakai saat Grafana pertama kali start; ganti sesudahnya dengan `docker compose exec grafana grafana cli admin reset-admin-password <baru>`. Instalasi lama (sebelum berkas ini ada):

```bash
(umask 077; openssl rand -hex 18 > grafana-admin.pass) && sudo chown 472 grafana-admin.pass
```

Isi `MM_ALERT_EMAIL`, `MM_ALERT_FROM`, `MM_ALERT_STARTTLS_POLICY` di `.env`. Grafana menolak start bila `grafana-admin.pass` tidak terbaca uid 472, agar tidak jatuh ke login bawaan `admin/admin`.

| Alert | Kondisi | Tingkat |
|---|---|---|
| Engine tidak terjangkau atau DB mati | `up` atau `mm_up` = 0 selama 2 menit | kritis |
| Worker tidak berdenyut | denyut > 2 menit selama 5 menit | kritis |
| Backup tidak berjalan | tidak ada backup sukses 26 jam (atau belum pernah) | kritis |
| Ruang disk data hampir habis | kosong < 15% selama 10 menit | kritis |
| Antrean job tertahan | job antre tertua > 15 menit | peringatan |
| Job berjalan terlalu lama | > 2 jam | peringatan |
| Job baru gagal permanen | job `failed` bertambah dalam 15 menit | peringatan |
| Rekaman macet | rekaman menunggu potongan, tanpa potongan baru > 3 jam | peringatan |
| Permintaan hak subjek data lewat tenggat | ada DSR lewat tenggat (UU PDP) | peringatan |
| Banyak error server | 5xx > 5% selama 10 menit | peringatan |

Tindakan per alert: `RUNBOOK.md`. Retensi metrik 30 hari. Ambang ada di `monitoring/grafana/provisioning/alerting/rules.yaml`.

## Catatan

- **Transkripsi nyata:** build engine dengan `MM_ENGINE_EXTRAS=postgres,audio,whisper,embed`, mount model ke worker (mis. `- /srv/models:/models:ro`), isi `MM_ASR=whisper` dan `MM_WESPEAKER_ONNX=/models/…`. Default pilot `MM_ASR=fake` hanya untuk uji alur.
- **Build di balik proxy dengan TLS inspection:** `MM_BUILD_CA=/path/ca.crt` (dipasang sebagai build secret, tidak tertanam di image).
- **Kunci:** image memakai `MM_REQUIRE_KEYS=1`, jadi engine/worker menolak start bila `MM_*_KEY` kosong (kunci tidak dibuat diam-diam di volume data).
- Backup/restore dan monitoring: lihat bagian berikutnya setelah tersedia.
