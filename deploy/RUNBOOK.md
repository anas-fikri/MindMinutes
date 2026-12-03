# Runbook operasional MindMinutes (pilot)

Untuk admin server yang menerima alert atau laporan pengguna. Semua perintah dijalankan dari folder `deploy/` di server. Pemasangan, backup, dan monitoring dijelaskan di `README.md`; dokumen ini hanya berisi tindakan.

Setiap langkah yang menyentuh data pribadi (melihat isi DB, menyalin backup, memulihkan) dicatat di log insiden: siapa, kapan, alasannya. DPO diberi tahu untuk semua yang menyangkut data peserta.

## Pemeriksaan pertama (semua alert)

```bash
docker compose ps
```

```bash
./smoke.sh
```

```bash
docker compose logs --since 30m engine worker db web | tail -200
```

`docker compose ps` menunjukkan layanan yang mati atau tidak sehat. `smoke.sh` membuktikan apa yang dilihat pengguna. Log jangan disalin ke luar server tanpa disaring: bisa berisi email dan nama.

## Alert

### Engine tidak terjangkau atau DB mati

Dampak: aplikasi review dan perekam tidak bisa menyimpan atau menampilkan apa pun. Rekaman yang sedang berjalan ditahan tablet (antrean lokal) dan dikirim ulang setelah pulih.

1. `docker compose ps engine db`. Bila `db` tidak sehat: `docker compose logs --tail 100 db`. Penyebab umum: disk penuh (lihat alert disk), kata sandi `db.env` diubah setelah volume dibuat.
2. Bila `engine` restart terus: `docker compose logs --tail 100 engine`. `ValueError: MM_..._KEY wajib diisi` = `.env` kehilangan kunci; pulihkan `.env` dari cadangan kunci, jangan membuat kunci baru (data lama tidak akan terbaca).
3. `docker compose up -d`, tunggu sehat, `./smoke.sh`.

### Worker tidak berdenyut

Dampak: rekaman tidak ditranskripsi, retensi (penghapusan audio terjadwal) tidak jalan.

1. `docker compose logs --tail 200 worker`. Cari traceback atau `Killed` (kehabisan memori saat transkripsi).
2. `docker compose up -d worker`. Job yang sedang berjalan saat worker mati tetap berstatus `running` (diperbaiki di T-z603); kembalikan ke antrean bila tidak ada worker lain:

```bash
docker compose exec db psql -U mm -d mm -c "UPDATE jobs SET status='queued' WHERE status='running'"
```

3. Kehabisan memori berulang: tambah RAM server atau pakai model ASR lebih kecil (`MM_ASR`, lihat `engine/README.md`).

### Antrean job tertahan / Job berjalan terlalu lama

Dampak: notulen terlambat tersedia untuk review.

1. Pastikan worker hidup (alert di atas).
2. Lihat job tertua:

```bash
docker compose exec db psql -U mm -d mm -c "SELECT id, kind, status, attempts, run_after, updated_at FROM jobs WHERE status IN ('queued','running') ORDER BY id LIMIT 10"
```

3. Satu job `running` berjam-jam pada rapat biasa (bukan rapat > 3 jam) berarti worker macet: `docker compose restart worker`, lalu kembalikan job ke antrean seperti di atas.

### Job baru gagal permanen

Dampak: satu rapat berstatus gagal; notulis tidak bisa me-review.

1. Lihat penyebab (pesan error, tanpa isi rapat):

```bash
docker compose exec db psql -U mm -d mm -c "SELECT id, kind, attempts, left(last_error, 300) FROM jobs WHERE status='failed' ORDER BY updated_at DESC LIMIT 5"
```

2. Perbaiki penyebab (model ASR tidak ada, audio rusak, disk penuh). Coba ulang satu job setelah diperbaiki:

```bash
docker compose exec db psql -U mm -d mm -c "UPDATE jobs SET status='queued', attempts=0, run_after=now() WHERE id=<ID>"
```

3. Audio memang rusak: beri tahu organizer; notulen bisa ditulis manual dari aplikasi review.

### Ruang disk data hampir habis

Dampak: saat penuh, potongan audio baru gagal disimpan dan DB bisa berhenti.

1. `df -h` dan `docker system df`. Pemakai terbesar biasanya volume `engine-data` (audio), `db-data`, `prometheus-data`, dan folder `backups/`.
2. Aman dihapus: image lama (`docker image prune`), backup di server yang sudah tersalin ke NAS (sisakan minimal 3). Jangan menghapus berkas di volume `engine-data` dengan tangan: retensi audio diatur aplikasi dan tercatat di audit.
3. Cek retensi berjalan (`docker compose logs worker | grep retensi`). Bila perlu jalankan sekarang: `docker compose exec engine mm-engine purge`.
4. Jangka panjang: perbesar disk atau pendekkan retensi audio sesuai kebijakan DPO.

### Permintaan hak subjek data lewat tenggat

Dampak: kewajiban UU PDP terhadap peserta terlambat.

Ini tugas DPO, bukan admin server. Teruskan alert ke DPO; DPO menindaklanjuti di konsol DPO (antrean permintaan). Admin tidak mengubah status permintaan lewat DB.

### Banyak error server

1. `docker compose logs --since 15m engine | grep -E "ERROR|Traceback" | tail -50`.
2. Baru saja upgrade: rollback (lihat di bawah).
3. Error dari DB (koneksi habis, disk): tangani penyebabnya, lalu `docker compose restart engine`.

### Backup tidak berjalan

Dampak: titik pulih (RPO) memburuk setiap jam.

1. `tail -50 /var/log/mindminutes-backup.log`. Pesan dari `backup.sh` menyebut penyebabnya (age tidak terpasang, `backup.recipients` kosong, disk penuh, stack mati).
2. Jalankan manual: `./backup.sh`. Berhasil = alert padam dalam beberapa menit.
3. Cek cron masih ada: `sudo crontab -l | grep backup`.
4. Cek salinan ke NAS juga jalan.

## Insiden data pribadi

Contoh: laptop admin berisi backup hilang, akun admin dipakai orang lain, server dibobol, notulen terkirim ke orang yang salah.

1. **Hentikan kebocoran.** Cabut akses yang bocor:
   - Sesi satu orang: `docker compose exec engine mm-engine revoke-sessions --person <email-atau-id>`.
   - Semua sesi web (semua orang harus masuk ulang): `docker compose exec engine mm-engine revoke-sessions --all`.
   - Tablet hilang: konsol Admin → Perangkat ruangan → cabut, atau `docker compose exec engine mm-engine revoke-device <device_id>`.
   - Peran admin/DPO: `mm-engine revoke-role --person <email> --role admin`.
2. **Amankan bukti** sebelum memperbaiki: salin log (`docker compose logs > insiden-<tanggal>.log`), jalankan `docker compose exec engine mm-engine verify-audit`, buat backup. Simpan di tempat terbatas.
3. **Beri tahu DPO segera.** UU PDP mewajibkan pemberitahuan tertulis kepada subjek data dan lembaga pengawas paling lambat 3 × 24 jam bila perlindungan data pribadi gagal (isi: data apa yang terungkap, kapan dan bagaimana, upaya penanganan dan pemulihan). Keputusan dan isi pemberitahuan di tangan DPO/legal; admin menyiapkan faktanya.
4. **Kunci bocor** (isi `.env` atau `db.env` terungkap): lihat rotasi kunci di bawah. Backup terenkripsi age tetap aman selama kunci privat age tidak ikut bocor.
5. **Catat** urutan kejadian dan tindakan di log insiden.

## Restore

Langkah lengkap di `README.md` → Backup & restore. Ringkasnya:

1. Restore menimpa semua data. Bila server lama masih hidup dan datanya mungkin lebih baru, buat backup dulu (`./backup.sh`).
2. Siapkan: `.env` dan `db.env` dengan kunci yang sama dengan saat backup, kunci privat age dari tempat penyimpanan offline, image versi yang sama atau lebih baru.
3. `./restore.sh backups/mm-<waktu> <kunci-privat> --yes`. Skrip menolak sebelum menghapus apa pun bila backup diubah, kunci `.env` lain, skema lebih baru dari image, atau kunci privat salah.
4. `./smoke.sh`, masuk sebagai admin, buka satu rapat lama, dengarkan potongan audio.
5. Kembalikan kunci privat age ke tempat offline; hapus salinan sementaranya.

## Rotasi kunci dan kata sandi

| Rahasia | Cara ganti | Dampak |
|---|---|---|
| `MM_SESSION_KEY` | Ganti di `.env`, `docker compose up -d engine worker` | Kode verifikasi email yang belum dipakai jadi tidak berlaku. Sesi yang sudah masuk tetap jalan (cookie di-hash tanpa kunci); cabut semua sesi bila perlu dengan `mm-engine revoke-sessions --all`. |
| `MM_STORAGE_KEY`, `MM_VAULT_KEY` | **Belum didukung.** Tidak ada alat enkripsi ulang; mengganti kunci membuat semua audio dan sidik suara lama tidak terbaca, dan backup lama hanya bisa dipulihkan dengan `.env` lama (MAC backup terikat kunci ini). | Bila bocor: lindungi server dan backup, beri tahu DPO. Alat enkripsi ulang: task T-smj0. |
| Kata sandi DB aplikasi (`MM_DB_PASSWORD`, `MM_VAULT_DB_PASSWORD`) | `docker compose exec db psql -U postgres -c "ALTER ROLE mm PASSWORD '<baru>'"` (atau `mm_vault`), ubah di `.env`, `docker compose up -d` | Engine/worker restart singkat. |
| Superuser Postgres (`db.env`) | `ALTER ROLE postgres PASSWORD '<baru>'` lewat psql, lalu ubah `db.env` | Tidak ada; hanya untuk pemeliharaan. |
| Grafana admin | `docker compose exec grafana grafana cli admin reset-admin-password <baru>` | Tidak ada. Berkas `grafana-admin.pass` hanya dipakai saat pertama start. |
| Kunci age backup | Buat pasangan baru (`age-keygen`), ganti `backup.recipients` | Backup lama tetap butuh kunci privat lama: simpan keduanya sampai backup lama habis masa simpannya. |

Ketik kata sandi baru tanpa masuk ke riwayat shell (`set +o history`, atau lewat berkas sementara berizin 600 yang dihapus sesudahnya).

## Upgrade dan rollback

1. Baca catatan rilis dan catatan migrasi baru (`engine/migrations/versions/`).
2. `./backup.sh` (titik rollback).
3. `git pull && docker compose up -d --build`. `migrate` jalan sebelum engine/worker; bila gagal, layanan lama tidak diganti.
4. `./smoke.sh`, buka aplikasi, cek alert 10 menit pertama.
5. **Rollback** bila smoke gagal atau error 5xx naik:
   - Migrasi baru belum mengubah data: `git checkout <versi-lama> && docker compose up -d --build`.
   - Migrasi sudah jalan: image lama menolak skema yang lebih baru. Pulihkan backup langkah 2 dengan image lama (`restore.sh` memeriksa revisi skema). Data yang masuk sejak upgrade hilang: catat dan beri tahu organizer rapat terkait.

## Root CA (MM_TLS=internal)

Perangkat baru (laptop notulis, tablet) harus memasang root CA lokal Caddy sekali, kalau tidak muncul peringatan sertifikat dan perekam offline tidak terpasang.

```bash
docker compose cp web:/data/caddy/pki/authorities/local/root.crt ./mindminutes-root.crt
```

- Windows: klik ganda → Install Certificate → Local Machine → Trusted Root Certification Authorities. Lewat GPO untuk banyak laptop.
- Android (tablet): Pengaturan → Keamanan → Enkripsi & kredensial → Instal sertifikat → Sertifikat CA.
- iPad: kirim berkas, instal profil, lalu Pengaturan → Umum → Info → Pengaturan Kepercayaan Sertifikat → aktifkan.

Root CA ini ikut di backup (`caddy.tar.age`): restore ke server baru tidak perlu memasang ulang di perangkat. Kehilangan volume `caddy-data` tanpa backup = CA baru, semua perangkat pasang ulang.
