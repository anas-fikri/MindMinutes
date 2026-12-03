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

Dampak: aplikasi review dan perekam tidak bisa menyimpan atau menampilkan apa pun. Rapat baru tidak bisa mulai direkam (id rekaman dari server). Potongan audio rekaman yang sedang berjalan disimpan tablet (IndexedDB) dan dikirim ulang setelah pulih, begitu juga sinyal "rekaman selesai" (dikirim setelah semua potongan terunggah, juga setelah aplikasi dibuka ulang). Minta operator membuka lagi aplikasi perekam di tablet setelah engine pulih. Rekaman yang tetap tertinggal ditangkap alert "Rekaman macet".

1. `docker compose ps -a engine db migrate`. Bila `db` tidak sehat: `docker compose logs --tail 100 db` (penyebab umum: disk penuh, lihat alert disk). Bila `db` sehat tapi `migrate` gagal atau engine tidak start: `docker compose logs migrate engine`; `password authentication failed` = `MM_DB_PASSWORD`/`MM_VAULT_DB_PASSWORD` di `.env` tidak sama dengan kata sandi role di DB (lihat rotasi kata sandi DB). Mengubah `db.env` setelah volume dibuat tidak berpengaruh apa pun.
2. Bila `engine` restart terus: `docker compose logs --tail 100 engine`. `ValueError: MM_..._KEY wajib diisi` = `.env` kehilangan kunci; pulihkan `.env` dari cadangan kunci, jangan membuat kunci baru (data lama tidak akan terbaca).
3. `docker compose up -d`, tunggu sehat, `./smoke.sh`.

### Worker tidak berdenyut

Dampak: rekaman tidak ditranskripsi, retensi (penghapusan audio terjadwal) tidak jalan.

1. `docker compose logs --tail 200 worker`. Cari traceback atau `Killed` (kehabisan memori saat transkripsi).
2. `docker compose restart worker` (container yang masih "Up" tapi tidak sehat tidak dipulihkan oleh `up -d`). Job yang sedang berjalan saat worker mati diambil ulang otomatis paling lambat 2 menit setelah worker hidup (lease job habis karena tidak diperpanjang). Tidak perlu SQL manual. Tiap pengambilan ulang dihitung satu percobaan: job yang terus menjatuhkan worker (mis. kehabisan memori pada rekaman tertentu) berhenti setelah 6 percobaan menjadi `failed` dengan pesan `worker berhenti saat memproses`, dan rapatnya ikut gagal (lihat "Job baru gagal permanen").

3. Kehabisan memori berulang: tambah RAM server atau pakai model ASR lebih kecil (`MM_ASR`, lihat `engine/README.md`).

### Antrean job tertahan / Job berjalan terlalu lama

Dampak: notulen terlambat tersedia untuk review.

1. Pastikan worker hidup (alert di atas).
2. Lihat job tertua:

```bash
docker compose exec db psql -U mm -d mm -c "SELECT id, kind, status, attempts, run_after, updated_at FROM jobs WHERE status IN ('queued','running') ORDER BY id LIMIT 10"
```

3. Satu job `running` berjam-jam pada rapat biasa (bukan rapat > 3 jam) berarti worker hidup tapi macet (lease tetap diperpanjang, jadi tidak diambil ulang sendiri): `docker compose restart worker`. Job diambil ulang otomatis dalam 2 menit; `updated_at` berganti ke waktu klaim baru dan alert padam.

### Job baru gagal permanen

Dampak: satu rapat berstatus gagal; notulis tidak bisa me-review.

1. Lihat penyebab (pesan error, tanpa isi rapat):

```bash
docker compose exec db psql -U mm -d mm -c "SELECT id, kind, attempts, left(last_error, 300) FROM jobs WHERE status='failed' ORDER BY updated_at DESC LIMIT 5"
```

2. Perbaiki penyebab (model ASR tidak ada, audio rusak, disk penuh). Coba ulang satu job setelah diperbaiki. Syarat `status='failed'` wajib: menjalankan ulang job yang sudah `done` menghapus transkrip dan hasil review rapat itu. Hasil harus `UPDATE 1`:

```bash
docker compose exec db psql -U mm -d mm -c "UPDATE jobs SET status='queued', attempts=0, run_after=now() WHERE id=<ID> AND status='failed'"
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

### Rekaman macet

Alert: rekaman yang masih menunggu potongan (berstatus merekam, atau sudah selesai tapi potongannya belum lengkap) tanpa potongan baru lebih dari 3 jam (`mm_recordings_stale`). Dampak: rapat tidak muncul di "Rapat saya", notulen tidak pernah keluar, audionya tidak ikut retensi. Penyebab: tablet tidak sempat mengirim potongan terakhir atau sinyal selesai (aplikasi ditutup, tablet mati, data browser dihapus).

1. Cari rekamannya:

```bash
docker compose exec db psql -U mm -d mm -c "SELECT r.id, r.status, r.meeting_id, r.started_at, r.total_chunks, count(c.seq) AS potongan, max(c.received_at) AS terakhir FROM recordings r LEFT JOIN chunks c ON c.recording_id = r.id WHERE r.status IN ('recording','finishing') GROUP BY r.id ORDER BY r.started_at"
```

2. Buka aplikasi perekam di tablet ruang itu dan biarkan terbuka beberapa menit: potongan dan sinyal selesai yang tersimpan di tablet terkirim sendiri. Cek lagi query di atas.
3. Bila tablet tidak bisa dipakai lagi (rusak, data browser terhapus), selesaikan dari server dengan potongan yang sudah diterima:

```bash
docker compose exec engine mm-engine finish-recording --recording <id>
```

Total potongan ditetapkan ke yang sudah diterima (juga untuk rekaman `finishing` yang menunggu potongan yang tak akan datang), rekaman lalu diproses seperti biasa dan tercatat `recording.finished` oleh `admin:cli`. Potongan yang masih tersisa di tablet ditolak dan dibuang tablet. Exit 3 = urutan potongan bolong (ada potongan yang belum sampai) atau tidak ada potongan sama sekali: kembali ke langkah 2, potongan yang hilang hanya ada di tablet. Jangan mengubah tabel `recordings` dengan tangan.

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
   - Peran admin/DPO: `docker compose exec engine mm-engine revoke-role --person <email> --role admin`.
   - Akun dipakai orang lain: konsol Admin → Pengguna → nonaktifkan akun (login diblokir, sesi dicabut, tercatat di audit). Mencabut sesi saja tidak cukup: kata sandi yang bocor bisa dipakai masuk lagi. Tanpa web: `docker compose exec engine mm-engine deactivate --person <email-atau-id>`. Kode "Lupa kata sandi" tidak dikirim ke akun nonaktif, jadi: aktifkan kembali saat pemiliknya siap, pemilik langsung meminta "Lupa kata sandi" dan menggantinya (semua sesi lama ikut keluar), lalu DPO cek audit untuk login di jeda itu. Akun SSO: ganti kata sandi di IdP dulu, baru aktifkan kembali.
   - Tinjau apa yang dilakukan akun itu: DPO membuka konsol DPO → Audit (perlu peran DPO; admin saja mendapat 403), saring per pelaku. Perhatikan `role.changed`, perangkat dipasangkan, domain diizinkan, kebijakan pendaftaran, ekspor notulen.
2. **Amankan bukti** sebelum memperbaiki: salin log ke folder terbatas di luar repo (`sudo install -d -m 700 /root/insiden && docker compose logs | sudo sh -c 'umask 077; cat > /root/insiden/log-$(date +%F).txt'`; berisi nama dan email), jalankan `docker compose exec engine mm-engine verify-audit`, buat backup.
3. **Beri tahu DPO segera.** UU PDP mewajibkan pemberitahuan tertulis kepada subjek data dan lembaga pengawas paling lambat 3 × 24 jam bila perlindungan data pribadi gagal (isi: data apa yang terungkap, kapan dan bagaimana, upaya penanganan dan pemulihan). Keputusan dan isi pemberitahuan di tangan DPO/legal; admin menyiapkan faktanya.
4. **Kunci bocor** (isi `.env` atau `db.env` terungkap): lihat rotasi kunci di bawah. Backup terenkripsi age tetap aman selama kunci privat age tidak ikut bocor.
5. **Catat** urutan kejadian dan tindakan di log insiden.

## Restore

Langkah lengkap di `README.md` → Backup & restore. Ringkasnya:

1. Restore menimpa semua data dan **membatalkan semua yang terjadi sesudah backup**, termasuk penarikan persetujuan, penghapusan sidik suara, dan DSR yang sudah diselesaikan. Beri tahu DPO sebelum restore. Bila server lama masih hidup, buat backup dulu (`./backup.sh`), lalu simpan semua yang berubah sesudah waktu backup yang akan dipulihkan (`created=` di `manifest.txt`) ke folder insiden terbatas. Hanya tabel ini yang menyimpan catatan penyelesaian DSR dan penarikan persetujuan; audit hanya mencatat status:

   ```bash
   T=20261203T020000Z   # created= dari manifest backup yang akan dipulihkan
   sudo install -d -m 700 /root/insiden
   ekspor() { docker compose exec -T db psql -U mm -d mm -c "\copy ($2) TO STDOUT WITH CSV HEADER" </dev/null | sudo sh -c "umask 077; cat > /root/insiden/$1-$T.csv"; }
   ekspor dsr "SELECT id, person_id, kind, meeting_id, details, status, created_at, due_at, resolved_at, resolution FROM data_requests WHERE created_at >= '$T' OR resolved_at >= '$T' ORDER BY created_at"
   ekspor persetujuan "SELECT subject_key, purpose, scope, granted, decided_at, withdrawn_at FROM consent_records WHERE decided_at >= '$T' OR withdrawn_at >= '$T' ORDER BY decided_at"
   ekspor audit "SELECT id, at, actor, action, resource, detail FROM audit_events WHERE at >= '$T' ORDER BY id"
   ```

   Berkas berisi data pribadi: hanya DPO dan admin yang membukanya, hapus setelah langkah 5 selesai dan dicatat.
2. Siapkan: `.env` dan `db.env` dengan kunci yang sama dengan saat backup, kunci privat age dari tempat penyimpanan offline, image versi yang sama atau lebih baru.
3. `./restore.sh backups/mm-<waktu> <kunci-privat> --yes`. Skrip menolak sebelum menghapus apa pun bila backup diubah, `MM_STORAGE_KEY`/`MM_VAULT_KEY` lain, skema lebih baru dari image, atau kunci privat salah. Kata sandi DB di `.env` tidak diperiksa lebih dulu: pastikan sama dengan kata sandi role di server ini.
4. **Terapkan ulang pencabutan akses** sebelum `web` dinyalakan (`restore.sh` membiarkannya mati). Restore menghidupkan lagi semua yang dicabut sesudah backup: tablet, sesi, akun nonaktif, peran, kata sandi lama. Dari `audit-*.csv`:
   - Selalu: `docker compose exec engine mm-engine revoke-sessions --all`.
   - `device.revoked`: `docker compose exec engine mm-engine revoke-device <device_id>`.
   - `role.changed` yang mencabut peran: `docker compose exec engine mm-engine revoke-role --person <id> --role <admin|dpo>`.
   - `domain.removed`: `docker compose exec engine mm-engine disallow-domain <domain>`. `settings.registration`: `docker compose exec engine mm-engine set-registration <open|directory|off>` (nilai terakhir).
   - `auth.identity_unbound`: `docker compose exec engine mm-engine unbind-sso --person <id>`.
   - `person.deactivated` dan `auth.password_reset` (kata sandi lama berlaku lagi): `docker compose exec engine mm-engine deactivate --person <id>`. Perintah menolak (exit 3) bila orang itu admin aktif terakhir: beri peran admin ke orang tepercaya lain dulu (`grant-role --person <email> --role admin`), jangan pakai `--force` kecuali siap tanpa admin. Pemilik yang sudah reset diaktifkan lagi (`mm-engine activate --person <id>` atau konsol Admin) saat ia siap, lalu langsung reset ulang (urutan di "Akun dipakai orang lain").
   - Yang hilang ke arah sebaliknya: tablet yang dipasangkan sesudah backup (`device.paired`) menolak merekam ("token tidak valid"); pasangkan ulang lewat konsol Admin → Perangkat ruangan sebelum rapat pertama. Pengguna dan peran baru (`person.created`, `role.changed` yang memberi peran) dibuat ulang.
   - Tanpa `audit-*.csv` (server lama mati): tetap jalankan `revoke-sessions --all`, lalu susun daftar pencabutan sejak `created=` dari log insiden dan dari admin/DPO. Anggap keadaan backup belum tepercaya sampai daftar itu dikonfirmasi.

   Lalu `docker compose up -d --wait web`, `./smoke.sh`, masuk sebagai admin, buka satu rapat lama, dengarkan potongan audio.
5. Terapkan ulang tindakan privasi dari langkah 1 agar orang yang sudah menarik persetujuan tidak dikenali lagi:
   - Sidik suara yang sudah dihapus: `docker compose exec engine mm-engine delete-voiceprint --person <id>` (tercatat `voiceprint.deleted`).
   - Penarikan persetujuan (rekaman, sidik suara, ringkasan AI lokal) di `persetujuan-*.csv` (`withdrawn_at` terisi atau `granted=f`): belum ada jalur operator (task T-c3gd). Tanpa ini perekam menerima lagi persetujuan rekaman lama dan orang itu terekam tanpa ditanya. DPO menghubungi orangnya untuk menarik ulang di "Privasi Saya"; sampai itu, DPO memberi tahu organizer rapat yang dihadiri orang itu agar menganggapnya tidak setuju (notulen manual, atau minta persetujuan per rapat), dan sidik suaranya dihapus dengan perintah di atas.
   - `voiceprint.paused` di `audit-*.csv` (jeda sidik suara hilang, orang itu dikenali lagi): belum ada jalur operator (task T-c3gd). DPO menghubungi orangnya untuk menjeda ulang di "Privasi Saya"; sampai itu berlaku aturan sementara yang sama dengan penarikan persetujuan, atau hapus sidik suaranya bila orangnya setuju.
   - `segment.not_me` ("Ini bukan saya" hilang, nama salah kembali di transkrip): organizer rapat mengulang koreksi di aplikasi review; rapat dan ucapannya ada di kolom `resource`.
   - DSR di `dsr-*.csv` hilang semua dari aplikasi, termasuk yang masih terbuka; belum ada jalur operator untuk mendaftarkannya ulang (task T-c3gd). DPO menghubungi tiap pemohon agar mengajukan ulang di "Privasi Saya" (tenggat dihitung dari pengajuan awal di CSV). Untuk yang sudah selesai: status di konsol DPO tidak menjalankan apa pun, jadi DPO mengulang tindakan yang tertulis di kolom `resolution` (koreksi, penghapusan, pembatasan), lalu menutupnya lagi.
6. Kembalikan kunci privat age ke tempat offline; hapus salinan sementaranya.

## Rotasi kunci dan kata sandi

| Rahasia | Cara ganti | Dampak |
|---|---|---|
| `MM_SESSION_KEY` | Ganti di `.env`, `docker compose up -d engine worker` | Kode verifikasi email yang belum dipakai jadi tidak berlaku. Token SSO tersimpan tidak terbaca lagi, sehingga keluar dari sesi SSO lama tidak ikut mengakhiri sesi di IdP. Sesi yang sudah masuk tetap jalan (cookie di-hash tanpa kunci); cabut semua sesi bila perlu dengan `mm-engine revoke-sessions --all`. |
| `MM_STORAGE_KEY`, `MM_VAULT_KEY` | **Belum didukung.** Tidak ada alat enkripsi ulang; mengganti kunci membuat semua audio, bukti persetujuan lisan (juga `MM_STORAGE_KEY`), dan sidik suara lama tidak terbaca, dan backup lama hanya bisa dipulihkan dengan `.env` lama (MAC backup terikat kunci ini). | Bila bocor: lindungi server dan backup, beri tahu DPO. Alat enkripsi ulang: task T-smj0. |
| Kata sandi DB aplikasi (`MM_DB_PASSWORD`, `MM_VAULT_DB_PASSWORD`) | `docker compose exec db psql -U postgres -c "ALTER ROLE mm PASSWORD '<baru>'"` (atau `mm_vault`), ubah di `.env`, `docker compose up -d` | Container `db`, engine, dan worker dibuat ulang (kata sandi ikut di konfigurasi `db`); jeda beberapa detik. |
| Superuser Postgres (`db.env`) | `ALTER ROLE postgres PASSWORD '<baru>'` lewat psql, lalu ubah `db.env` | Tidak ada; hanya untuk pemeliharaan. |
| Grafana admin | `docker compose exec grafana grafana cli admin reset-admin-password <baru>` | Tidak ada. Isi `grafana-admin.pass` hanya berlaku saat pertama start, tetapi berkasnya jangan dihapus atau dikosongkan: Grafana menolak start tanpa berkas itu. |
| Kunci age backup | Buat pasangan baru (`age-keygen`), ganti `backup.recipients` | Backup lama tetap butuh kunci privat lama: simpan keduanya sampai backup lama habis masa simpannya. |

Ketik kata sandi baru tanpa masuk ke riwayat shell (`set +o history`, atau lewat berkas sementara berizin 600 yang dihapus sesudahnya).

## Upgrade dan rollback

1. Baca catatan rilis dan catatan migrasi baru (`engine/migrations/versions/`).
2. `./backup.sh` (titik rollback).
3. `git pull && docker compose up -d --build`. `migrate` jalan sebelum engine/worker; bila gagal, layanan lama tidak diganti.
4. `./smoke.sh`, buka aplikasi, cek alert 10 menit pertama.
5. **Rollback** bila smoke gagal atau error 5xx naik:
   - Rilis tanpa migrasi baru: `git checkout <versi-lama> && docker compose up -d --build`.
   - Rilis dengan migrasi: `migrate` di langkah 3 sudah menaikkan revisi skema, dan image lama menolaknya. `git checkout <versi-lama> && docker compose build`, lalu pulihkan backup langkah 2 (`restore.sh`). Data yang masuk sejak upgrade hilang, termasuk pencabutan akses dan tindakan privasi: ikuti langkah 1, 4, dan 5 bagian Restore, beri tahu organizer rapat terkait.

## Root CA (MM_TLS=internal)

Perangkat baru (laptop notulis, tablet) harus memasang root CA lokal Caddy sekali, kalau tidak muncul peringatan sertifikat dan perekam offline tidak terpasang.

```bash
docker compose cp web:/data/caddy/pki/authorities/local/root.crt ./mindminutes-root.crt
```

- Windows: klik ganda → Install Certificate → Local Machine → Trusted Root Certification Authorities. Lewat GPO untuk banyak laptop.
- Android (tablet): Pengaturan → Keamanan → Enkripsi & kredensial → Instal sertifikat → Sertifikat CA.
- iPad: kirim berkas, instal profil, lalu Pengaturan → Umum → Info → Pengaturan Kepercayaan Sertifikat → aktifkan.

Root CA ini ikut di backup (`caddy.tar.age`): restore ke server baru tidak perlu memasang ulang di perangkat. Kehilangan volume `caddy-data` tanpa backup = CA baru, semua perangkat pasang ulang.
