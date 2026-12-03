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
for f in mm.dump.age mm_vault.dump.age data.tar.age caddy.tar.age manifest.txt SHA256SUMS; do
  [ -f "$SRC/$f" ] || { echo "restore: $SRC/$f tidak ada" >&2; exit 1; }
done
(cd "$SRC" && sha256sum -c --quiet SHA256SUMS) || { echo "restore: checksum tidak cocok; backup rusak" >&2; exit 1; }
# Kunci privat cocok? (gagal di sini lebih baik daripada setelah DB dihapus)
# (|| true: head menutup pipa setelah 5 byte; SIGPIPE age bukan kegagalan, hasil dinilai dari grep)
{ age -d -i "$ID" "$SRC/mm.dump.age" 2>/dev/null || true; } | head -c 5 | grep -q PGDMP || { echo "restore: kunci privat salah atau dump rusak" >&2; exit 1; }
echo "restore: dari $SRC"; sed 's/^/  /' "$SRC/manifest.txt"

dc() { docker compose "$@"; }
open() { age -d -i "$ID" "$SRC/$1"; }

dc up -d --wait db
dc stop web worker engine

for db in mm mm_vault; do
  owner=$db
  dc exec -T db psql -U postgres -v ON_ERROR_STOP=1 -q -d postgres \
    -c "DROP DATABASE IF EXISTS $db WITH (FORCE)" -c "CREATE DATABASE $db OWNER $owner" -c "REVOKE ALL ON DATABASE $db FROM PUBLIC"
  open "$db.dump.age" | dc exec -T db pg_restore -U postgres -d "$db" --exit-on-error --single-transaction --no-owner --role="$owner"
done

# Volume dipulihkan lewat container sekali pakai (image yang sama, user yang sama), isi lama dihapus dulu.
open data.tar.age | dc run --rm --no-deps -T --entrypoint sh engine -c 'find /data -mindepth 1 -delete && tar -C /data -xf -'
open caddy.tar.age | dc run --rm --no-deps -T --entrypoint sh web -c 'find /data -mindepth 1 -delete && tar -C /data -xf -'

dc up -d --wait   # migrate jalan dulu (backup dari versi lebih lama ikut di-upgrade)
dc exec -T engine mm-engine verify-audit
# Kunci di .env harus sama dengan saat backup; kalau tidak, audio & sidik suara tidak terbaca walau restore "berhasil".
dc exec -T engine mm-engine verify-keys || { echo "restore: MM_*_KEY di .env BUKAN kunci saat backup. Pasang kunci yang benar lalu: docker compose up -d --force-recreate engine worker" >&2; exit 1; }
echo "restore: selesai. Jalankan ./smoke.sh lalu periksa login admin."
