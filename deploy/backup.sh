#!/usr/bin/env bash
# Backup terenkripsi stack MindMinutes. Jalankan dari server, stack sedang jalan:  ./backup.sh
# Isi (semua dienkripsi age ke kunci publik di backup.recipients; server TIDAK menyimpan kunci privat):
#   mm.dump.age        pg_dump DB utama (rapat, transkrip, notulen, akun, audit)
#   mm_vault.dump.age  pg_dump vault biometrik (vektor sudah terenkripsi MM_VAULT_KEY)
#   data.tar.age       volume engine-data (audio terenkripsi MM_STORAGE_KEY)
#   caddy.tar.age      volume caddy-data (sertifikat + CA internal; tanpa ini tablet harus memasang root CA lagi)
#   manifest.txt, SHA256SUMS, SHA256SUMS.mac (HMAC dengan kunci turunan MM_STORAGE_KEY+MM_VAULT_KEY: restore menolak
#   backup yang diubah, mis. di NAS, atau .env berkunci lain, SEBELUM data dihapus)
# TIDAK berisi .env/db.env (MM_*_KEY, kata sandi): cadangkan terpisah. Tanpa kunci yang sama, audio & sidik suara hilang.
# Env: MM_BACKUP_DIR (default ./backups), MM_BACKUP_KEEP (default 14 backup terakhir disimpan).
set -euo pipefail
cd "$(dirname "$0")"
command -v age >/dev/null || { echo "backup: butuh age (apt install age)" >&2; exit 1; }
[ -s backup.recipients ] || { echo "backup: backup.recipients kosong/tidak ada; lihat README (age-keygen)" >&2; exit 1; }
grep -q 'AGE-SECRET-KEY' backup.recipients && { echo "backup: backup.recipients berisi kunci PRIVAT; simpan hanya kunci publik (age1...)" >&2; exit 1; }

ROOT=${MM_BACKUP_DIR:-./backups}; KEEP=${MM_BACKUP_KEEP:-14}
case "$KEEP" in ''|*[!0-9]*|0) echo "backup: MM_BACKUP_KEEP harus angka >= 1" >&2; exit 1 ;; esac
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
umask 077
mkdir -p "$ROOT"
DEST="$ROOT/mm-$STAMP"; PART="$DEST.partial"
mkdir "$PART"
trap 'rm -rf "$PART"' EXIT   # backup setengah jadi tidak pernah terlihat seperti backup sah

seal() { age -R backup.recipients -o "$PART/$1"; }
dc() { docker compose "$@"; }

for db in mm mm_vault; do
  dc exec -T db pg_dump -U postgres -Fc "$db" | seal "$db.dump.age"
done
# Audio sesudah DB: berkas audio yang lebih baru dari dump hanya jadi yatim, bukan rujukan DB ke audio yang hilang.
# GNU tar exit 1 = berkas berubah/terhapus saat dibaca (unggahan, retensi): wajar di sistem hidup; exit 2 = gagal sungguhan.
dc exec -T engine sh -c 'tar -C /data --exclude=./keys --exclude="*.tmp" --warning=no-file-changed --warning=no-file-removed -cf - . || [ $? -eq 1 ]' | seal data.tar.age
# Container sekali pakai: tetap jalan walau web sengaja dimatikan (restore.sh membiarkannya mati sampai akses dicabut ulang).
dc run --rm --no-deps -T --entrypoint tar web -C /data -cf - . | seal caddy.tar.age

# Di luar echo agar set -e menangkap kegagalan psql; manifest tanpa revisi = backup yang tidak bisa di-restore.
rev=$(dc exec -T db psql -U postgres -d mm -Atc 'SELECT version_num FROM alembic_version')
[ -n "$rev" ] || { echo "backup: revisi skema (alembic_version) kosong" >&2; exit 1; }
{
  echo "created=$STAMP"
  echo "image=${MM_VERSION:-local}"
  echo "alembic=$rev"
  echo "git=$(git rev-parse --short HEAD 2>/dev/null || echo -)"
} > "$PART/manifest.txt"
(cd "$PART" && sha256sum ./*.age manifest.txt > SHA256SUMS)
dc exec -T engine mm-engine backup-mac < "$PART/SHA256SUMS" > "$PART/SHA256SUMS.mac"
[ -s "$PART/SHA256SUMS.mac" ] || { echo "backup: gagal membuat SHA256SUMS.mac" >&2; exit 1; }

mv "$PART" "$DEST"; trap - EXIT
echo "backup: $DEST ($(du -sh "$DEST" | cut -f1))"
# Tanda backup sukses untuk metrik mm_backup_last_age_seconds (alert bila > 26 jam)
dc exec -T engine touch /data/backup.last || echo "backup: peringatan: tanda backup.last gagal ditulis" >&2

# Retensi: hanya direktori buatan skrip ini (mm-YYYYmmddTHHMMSSZ), terbaru disimpan.
ls -1d "$ROOT"/mm-????????T??????Z 2>/dev/null | sort -r | tail -n +"$((KEEP + 1))" | while read -r old; do
  rm -rf -- "$old"; echo "backup: hapus lama $old"
done
