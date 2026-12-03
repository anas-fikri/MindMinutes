#!/bin/sh
# Uji asap setelah deploy/upgrade (read-only). Pakai dari folder deploy/ saat stack jalan: ./smoke.sh
# MM_SMOKE_IP: IP server bila dijalankan dari mesin lain (default 127.0.0.1).
set -eu
cd "$(dirname "$0")"
val() { grep "^$1=" .env | head -1 | cut -d= -f2-; }
WEB=$(val MM_WEB_HOST); REC=$(val MM_RECORDER_HOST); IP=${MM_SMOKE_IP:-127.0.0.1}
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
CA=""
if [ "$(val MM_TLS)" = "internal" ] || [ -z "$(val MM_TLS)" ]; then
  docker compose cp web:/data/caddy/pki/authorities/local/root.crt "$TMP/root.crt" >/dev/null 2>&1; CA="--cacert $TMP/root.crt"
fi
fail=0
ok() { printf '  ok    %s\n' "$1"; }
bad() { printf '  GAGAL %s\n' "$1"; fail=1; }
req() { # host path -> kode status; header di $TMP/h
  curl -sS $CA --resolve "$1:443:$IP" -o "$TMP/b" -D "$TMP/h" -w '%{http_code}' "https://$1$2"
}
expect() { [ "$(req "$1" "$2")" = "$3" ] && ok "$1$2 -> $3" || bad "$1$2 harus $3, dapat $(cat "$TMP/h" | head -1)"; }

echo "Host web ($WEB)"
expect "$WEB" / 200
for h in strict-transport-security content-security-policy x-content-type-options permissions-policy referrer-policy; do
  grep -qi "^$h:" "$TMP/h" && ok "header $h" || bad "header $h tidak ada"
done
grep -qi '^server:' "$TMP/h" && bad "header Server bocor" || ok "tanpa header Server"
expect "$WEB" /auth/config 200
grep -q '"password":true' "$TMP/b" && ok "engine menjawab /auth/config" || bad "isi /auth/config"
expect "$WEB" /v1/privacy 401  # path persis (ringkasan Privasi Saya) sampai ke engine
expect "$WEB" /v1/review/me 401
expect "$WEB" /v1/rooms/x/meetings 404
expect "$WEB" /healthz 404
expect "$WEB" /metrics 404
expect "$REC" /metrics 404
expect "$WEB" /openapi.json 404

echo "Host perekam ($REC)"
expect "$REC" / 200
expect "$REC" /v1/rooms/x/meetings 401
expect "$REC" /v1/review/meetings 404
expect "$REC" /auth/config 404

echo "Container"
uid=$(docker compose exec -T engine id -u 2>/dev/null || true)
case "$uid" in ""|*[!0-9]*) bad "uid engine tidak terbaca ('$uid')" ;; 0) bad "engine berjalan sebagai root" ;; *) ok "engine bukan root (uid $uid)" ;; esac
for svc in engine worker; do  # hanya nama variabel yang diperiksa, nilainya tidak dicetak
  names=$(docker compose exec -T "$svc" sh -c 'env | cut -d= -f1' 2>/dev/null || true)
  if [ -z "$names" ]; then bad "$svc tidak bisa diperiksa (container mati?)"
  elif printf '%s\n' "$names" | grep -qE '^(POSTGRES_PASSWORD|MM_DB_ADMIN_PASSWORD)$'; then bad "$svc menerima kata sandi superuser Postgres"
  else ok "$svc tanpa kata sandi superuser Postgres"; fi
done
for s in "engine 8000" "db 5432"; do
  set -- $s
  pub=$(docker compose port "$1" "$2" 2>/dev/null || true)  # tidak dipublikasikan: kosong atau ":0"
  case "$pub" in ""|":0") ok "$1:$2 tidak terekspos ke host" ;; *) bad "$1:$2 terekspos ke host ($pub)" ;; esac
done
docker compose exec -T engine mm-engine verify-audit >/dev/null && ok "rantai audit utuh" || bad "verify-audit"

[ $fail = 0 ] && echo "SEMUA LOLOS" || { echo "ADA YANG GAGAL"; exit 1; }
