#!/usr/bin/env bash
# Pulihkan backup dari ./backup.sh ke stack di folder ini. MENIMPA seluruh data rapat, vault, audio, dan sertifikat.
#   ./restore.sh <direktori-backup> <berkas-kunci-privat-age> --yes
# Syarat: .env berisi MM_*_KEY yang SAMA dengan saat backup (audio & sidik suara dienkripsi dengan kunci itu),
#         db.env ada, image sudah dibangun (docker compose build). Versi aplikasi boleh lebih baru: migrate jalan sesudahnya.
set -euo pipefail
cd "$(dirname "$0")"
usage() { echo "pakai: ./restore.sh <direktori-backup> <kunci-privat-age> --yes" >&2; exit 2; }
[ $# -eq 3 ] && [ "$3" = "--yes" ] || usage
SRC=$(cd "$1" && pwd); ID=$2
command -v age >/dev/null || { echo "restore: butuh age (apt install age)" >&2; exit 1; }
[ -r "$ID" ] || { echo "restore: kunci privat $ID tidak terbaca" >&2; exit 1; }
for f in mm.dump.age mm_vault.dump.age data.tar.age caddy.tar.age manifest.txt SHA256SUMS SHA256SUMS.mac; do
  [ -f "$SRC/$f" ] || { echo "restore: $SRC/$f tidak ada" >&2; exit 1; }
done
(cd "$SRC" && sha256sum -c --quiet SHA256SUMS) || { echo "restore: checksum tidak cocok; backup rusak" >&2; exit 1; }
dc() { docker compose "$@"; }
eng() { dc run --rm --no-deps -T engine mm-engine "$@"; }   # container sekali pakai; stack belum disentuh
# Keaslian + kunci: MAC dihitung ulang dengan kunci .env ini. Beda = backup diubah ATAU .env bukan kunci saat backup.
ERR=$(mktemp); trap 'rm -f "$ERR"' EXIT
mac=$(eng backup-mac < "$SRC/SHA256SUMS" 2>"$ERR") || {  # docker/.env/image gagal: tampilkan penyebabnya, bukan "backup diubah"
  echo "restore: tidak bisa menjalankan engine untuk memeriksa backup:" >&2; tail -5 "$ERR" >&2; exit 1; }
[ "$mac" = "$(cat "$SRC/SHA256SUMS.mac")" ] || {
  echo "restore: SHA256SUMS.mac tidak cocok: backup diubah, atau MM_STORAGE_KEY/MM_VAULT_KEY di .env bukan kunci saat backup. Tidak ada yang dihapus." >&2; exit 1; }
# Nama direktori harus sesuai waktu di manifest (yang dilindungi MAC): backup lama yang diganti nama jadi "terbaru" ketahuan.
created=$(sed -n 's/^created=//p' "$SRC/manifest.txt")
[ "$(basename "$SRC")" = "mm-$created" ] || {
  echo "restore: nama direktori $(basename "$SRC") tidak cocok dengan created=$created di manifest. Tidak ada yang dihapus." >&2; exit 1; }
rev=$(sed -n 's/^alembic=//p' "$SRC/manifest.txt")
eng has-revision "$rev" || { echo "restore: backup dari skema $rev yang lebih baru dari image ini; bangun image versi itu dulu. Tidak ada yang dihapus." >&2; exit 1; }
# Kunci privat cocok? (gagal di sini lebih baik daripada setelah DB dihapus)
# (|| true: head menutup pipa setelah 5 byte; SIGPIPE age bukan kegagalan, hasil dinilai dari grep)
{ age -d -i "$ID" "$SRC/mm.dump.age" 2>/dev/null || true; } | head -c 5 | grep -q PGDMP || { echo "restore: kunci privat salah atau dump rusak" >&2; exit 1; }
echo "restore: dari $SRC"; sed 's/^/  /' "$SRC/manifest.txt"

open() { age -d -i "$ID" "$SRC/$1"; }

dc up -d --wait db
dc stop web worker engine

for db in mm mm_vault; do
  owner=$db
  dc exec -T db psql -U postgres -v ON_ERROR_STOP=1 -q -d postgres \
    -c "DROP DATABASE IF EXISTS $db WITH (FORCE)" -c "CREATE DATABASE $db OWNER $owner" -c "REVOKE ALL ON DATABASE $db FROM PUBLIC"
  # Sebagai role pemilik (bukan superuser): dump yang dimanipulasi tidak bisa ALTER ROLE / COPY TO PROGRAM.
  open "$db.dump.age" | dc exec -T db pg_restore -U "$owner" -d "$db" --exit-on-error --single-transaction --no-owner
done
# Job yang sedang jalan saat backup dibuat: dikembalikan ke antrean agar langsung jalan (lease-nya juga akan habis sendiri).
# Hanya kolom status: skema backup bisa lebih lama dari image (migrate baru jalan saat up), kolom lease belum tentu ada.
# Token klaim lama di baris queued tidak berbahaya: klaim berikutnya menimpanya.
dc exec -T db psql -U mm -d mm -v ON_ERROR_STOP=1 -q -c "UPDATE jobs SET status='queued' WHERE status='running'"

# Volume dipulihkan lewat container sekali pakai (image yang sama, user yang sama), isi lama dihapus dulu.
open data.tar.age | dc run --rm --no-deps -T --entrypoint sh engine -c 'find /data -mindepth 1 -delete && tar -C /data -xf -'
open caddy.tar.age | dc run --rm --no-deps -T --entrypoint sh web -c 'find /data -mindepth 1 -delete && tar -C /data -xf -'

# Sebelum engine/worker hidup: kunci salah tidak boleh sempat menggagalkan job atau mengenkripsi unggahan baru.
eng verify-keys || { echo "restore: kunci .env tidak membuka data hasil restore; engine/worker TIDAK dinyalakan" >&2; exit 1; }
# web (Caddy) sengaja TIDAK dinyalakan: restore menghidupkan lagi tablet, sesi, akun, peran, dan kata sandi yang dicabut
# sesudah backup. Pengguna baru bisa masuk setelah admin menerapkan ulang tindakan itu (RUNBOOK.md -> Restore).
dc up -d --wait engine worker   # migrate jalan dulu (backup dari versi lebih lama ikut di-upgrade)
dc exec -T engine mm-engine verify-audit
echo "restore: data pulih; web BELUM dinyalakan. Terapkan ulang pencabutan akses (RUNBOOK.md -> Restore langkah 4), lalu: docker compose up -d --wait web && ./smoke.sh"
