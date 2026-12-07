# Panduan infra: MindMinutes di CT (LXC) Proxmox khusus

Untuk tim infra. Hasilnya satu CT berisi **hanya MindMinutes** (D-013), dijangkau dari LAN lewat HTTPS. Setelah CT siap, lanjut ke [`README.md`](README.md) (pasang pertama kali) dan [`RUNBOOK.md`](RUNBOOK.md) (operasional).

Kenapa CT khusus, bukan server yang sudah ada: survei Desember 2026 menunjukkan olympus kekurangan disk (sisa 33 GB) dan pandora kekurangan CPU (4 core, load 17). Keduanya juga dipakai bersama banyak aplikasi lain dengan port DB terbuka ke jaringan. Data rapat dan sidik suara (biometrik, UU PDP Ps. 4) perlu dipisah (DPIA R10).

## 1. Spesifikasi

| Sumber daya | Pilot (1–3 ruang) | Alasan |
|---|---|---|
| vCPU | **8** | Worker transkripsi memakai 4 thread (tetap di kode, task T-rh6j), sisanya untuk engine, DB, Caddy |
| RAM | **16 GB** | Whisper large-v3-turbo int8 ~2 GB, model sidik suara <0,5 GB, PostgreSQL, sisa untuk cache file |
| Swap | 4 GB | |
| Disk | **100 GB** | Image + model ~10 GB; audio rekaman ~10–30 MB/jam rapat, dihapus otomatis setelah 30 hari; backup lokal sebelum disalin keluar |
| OS | Ubuntu 22.04 atau 24.04 LTS (template standar Proxmox) | |
| GPU | tidak perlu untuk pilot | |
| Jaringan | IP statis di LAN kantor, **satu nama DNS untuk tiap host** (lihat §4) | |

Angka kecepatan transkripsi di server ini **belum diukur**. Uji di mesin pengembang: seluruh pipeline RTF ~0,7 (rapat 60 menit selesai ~42 menit). Ukur ulang setelah deploy (§7) sebelum menjanjikan waktu terbit notulen.

## 2. Buat CT

Di shell host Proxmox (sesuaikan ID, storage, template, IP, gateway):

```bash
pveam update && pveam available --section system | grep ubuntu
```

```bash
pct create 120 local:vztmpl/ubuntu-22.04-standard_22.04-1_amd64.tar.zst \
  --hostname notulen --cores 8 --memory 16384 --swap 4096 \
  --rootfs local-lvm:100 \
  --net0 name=eth0,bridge=vmbr0,ip=10.3.3.X/24,gw=10.3.3.1,firewall=1 \
  --nameserver 10.3.3.1 --searchdomain pcpexpress.com \
  --features nesting=1,keyctl=1 --unprivileged 1 --onboot 1
```

- `nesting=1,keyctl=1` wajib agar Docker bisa jalan di dalam CT unprivileged (sudah terbukti di olympus dan pandora).
- `firewall=1` di `net0` wajib agar aturan firewall per-CT (§3) berlaku.
- Zona waktu boleh UTC; aplikasi menyimpan UTC dan menampilkan WIB.

```bash
pct start 120 && pct enter 120
```

Di dalam CT: buat user admin (jangan kerja sebagai root), pasang Docker dari repo resmi:

```bash
apt-get update && apt-get install -y ca-certificates curl git
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" > /etc/apt/sources.list.d/docker.list
apt-get update && apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
adduser anas.fikri && usermod -aG sudo,docker anas.fikri
```

Cek: `docker run --rm hello-world` dan `docker compose version` (v2).

SSH (DPIA §4: akses root dibatasi): pasang kunci publik 2 admin TI di `~/.ssh/authorized_keys`, lalu di `/etc/ssh/sshd_config` set `PermitRootLogin no`, `PasswordAuthentication no`, `AllowUsers <admin1> <admin2>`, dan `systemctl restart ssh`. Pastikan berlaku (berkas di `/etc/ssh/sshd_config.d/` bisa menimpa): `sudo sshd -T | grep -Ei "permitrootlogin|passwordauthentication"` harus `no`. Uji login dari sesi baru sebelum menutup sesi lama. Anggota grup `docker` setara root: batasi ke admin yang sama.

## 3. Firewall

Pakai **firewall Proxmox per-CT**, bukan ufw di dalam CT: Docker menulis aturan iptables sendiri yang melewati ufw, dan ufw sering tidak jalan di CT unprivileged.

`/etc/pve/firewall/120.fw` di host:

```
[OPTIONS]
enable: 1
policy_in: DROP
policy_out: ACCEPT

[RULES]
IN ACCEPT -source 10.3.3.0/24 -p tcp -dport 443 # aplikasi web + perekam (LAN kantor)
IN ACCEPT -source <SUBNET_WIFI_TABLET> -p tcp -dport 443 # tablet ruang rapat
IN ACCEPT -source <IP_ADMIN> -p tcp -dport 22 # SSH admin
IN ACCEPT -p icmp
```

- Port 80 **tidak dibuka**: dengan CA internal, Caddy tidak butuh tantangan HTTP. Pengguna wajib mengetik `https://`.
- Firewall Datacenter dan node harus aktif agar aturan CT berlaku. **Hati-hati:** mengaktifkan firewall Datacenter dengan `policy_in: DROP` bisa mengunci akses GUI 8006/SSH ke host. Pastikan aturan izin untuk subnet admin sudah ada sebelum mengaktifkan.
- Keluar (`policy_out: ACCEPT`): dibutuhkan untuk SMTP `mail.pcpexpress.com:465`, unduh image/model saat build. Boleh diperketat setelah model terpasang.
- Port DB dan engine (8000) tidak pernah dipublikasikan oleh compose (`smoke.sh` memeriksa keduanya). Grafana hanya di `127.0.0.1:3000`, dibuka lewat SSH tunnel (`ssh -L 3000:127.0.0.1:3000 …`).

## 4. DNS dan sertifikat (pilihan A: CA internal)

Dua record A di DNS kantor menunjuk IP CT (nama boleh lain, isi juga di `.env`):

| Record | Untuk | `.env` |
|---|---|---|
| `notulen.pcpexpress.com` | aplikasi web: review, Privasi Saya, Admin, DPO | `MM_WEB_HOST` |
| `rekam.pcpexpress.com` | perekam tablet + halaman persetujuan tamu (QR) | `MM_RECORDER_HOST` |

Server kantor saat ini memakai resolver publik `1.1.1.1` (tidak ada DNS internal). Record bisa dibuat di DNS publik `pcpexpress.com` dengan IP privat (hanya bisa dijangkau dari LAN), atau di DNS internal bila ada. Perangkat tamu yang memindai QR harus berada di Wi-Fi yang bisa menjangkau CT.

`MM_TLS=internal`: Caddy membuat CA sendiri. Setelah `docker compose up`, ambil root CA:

```bash
docker compose cp web:/data/caddy/pki/authorities/local/root.crt ./mindminutes-root.crt
```

Pasang sebagai **trusted root** di setiap perangkat pilot. Tanpa ini browser menampilkan peringatan dan perekam (PWA) tidak bisa dipasang.

| Perangkat | Cara |
|---|---|
| Windows (laptop) | `certutil -addstore -f Root mindminutes-root.crt` (admin), atau lewat GPO untuk banyak laptop |
| macOS | buka berkas → Keychain *System* → set *Always Trust* |
| Android (tablet) | Settings → Security → Encryption & credentials → Install a certificate → **CA certificate** |
| iPad | kirim berkas → install profil → Settings → General → About → Certificate Trust Settings → aktifkan |
| Ponsel tamu (QR) | tidak dipasang: tamu akan melihat peringatan sertifikat. Bila ini tidak bisa diterima, pakai pilihan B (sertifikat Let's Encrypt via DNS-01) untuk `rekam.` |

CA ikut dibackup (`caddy.tar.age`), jadi restore tidak memaksa memasang ulang root CA.

## 5. `.env` khusus kantor

Jalankan `./gen-secrets.sh`, lalu isi (nilai rahasia jangan dikirim lewat chat/email):

```ini
MM_WEB_HOST=notulen.pcpexpress.com
MM_RECORDER_HOST=rekam.pcpexpress.com
MM_TLS=internal
MM_ALLOWED_EMAIL_DOMAINS=pcpexpress.com
MM_REGISTRATION=directory

MM_MAIL=smtp
MM_SMTP_HOST=mail.pcpexpress.com
MM_SMTP_PORT=465
MM_SMTP_TLS=ssl
MM_SMTP_USER=<akun email layanan, mis. notulen@pcpexpress.com>
MM_SMTP_PASSWORD=<diisi langsung di server>
MM_MAIL_FROM=MindMinutes <notulen@pcpexpress.com>
```

SMTP sudah diverifikasi dari jaringan kantor (D-012): port 465 terbuka, sertifikat mencantumkan `mail.pcpexpress.com` (SAN), verifikasi TLS lulus. Alert Grafana memakai server yang sama; dengan port 465 library mail Grafana memakai TLS langsung (belum diuji kirim, uji di §7).

**Cadangkan `MM_STORAGE_KEY`, `MM_VAULT_KEY`, `MM_SESSION_KEY` di password manager tim, terpisah dari backup.** Tanpa kunci, audio dan sidik suara tidak bisa dibaca kembali.

## 6. Transkripsi nyata (belum teruji di stack Docker)

Stack bawaan memakai `MM_ASR=fake` (uji alur). Untuk transkripsi sungguhan:

1. Build engine dengan `MM_ENGINE_EXTRAS=postgres,audio,whisper,embed`.
2. Unduh model sekali ke host CT, mount read-only ke worker (`/srv/models:/models:ro`): model faster-whisper `large-v3-turbo` dan model sidik suara WeSpeaker ONNX.
3. `MM_ASR=whisper`, `MM_ASR_MODEL=/models/<folder model whisper>`, `MM_WESPEAKER_ONNX=/models/<berkas .onnx>`.

**Status:** jalur ini belum pernah dijalankan di container (filesystem engine read-only, unduh model saat pertama jalan, jumlah thread tetap 4). Dikerjakan di task **T-rh6j** sebelum pilot memakai audio nyata. Sampai itu selesai, pilot hanya bisa menguji alur (persetujuan, rekam, review, hak subjek).

## 7. Verifikasi setelah deploy

| Cek | Cara | Lulus bila |
|---|---|---|
| Stack sehat | `docker compose ps`, `./smoke.sh` | semua sehat, smoke lulus |
| Port tertutup | dari laptop LAN: `nc -vz <IP> 5432`, `8000`, `3000`, `80` | semua ditolak/timeout (firewall DROP); `443` terbuka |
| Email kode | daftar akun uji | kode masuk ke kotak surat |
| Alert email | Grafana → Alerting → Contact points → *Test* | email alert diterima |
| Root CA | buka `https://notulen…` dan `https://rekam…` di tablet | tanpa peringatan, perekam bisa dipasang |
| Backup | `./backup.sh`, lalu uji restore di CT lain | sesuai `RUNBOOK.md` |
| Kecepatan transkripsi | proses rekaman uji 10 menit (setelah T-rh6j) | catat RTF; target pilot: notulen siap < 1 jam setelah rapat 1 jam |

## 8. Backup CT

Di samping `backup.sh` (data aplikasi terenkripsi), jadwalkan `vzdump` CT di Proxmox ke storage terpisah. `vzdump` memulihkan seluruh CT; `backup.sh` memulihkan data ke CT mana pun. Keduanya **tidak** menyimpan kunci di luar `.env` CT, jadi cadangan kunci (§5) tetap wajib.
