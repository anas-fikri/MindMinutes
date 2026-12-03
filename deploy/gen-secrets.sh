#!/bin/sh
# Membuat deploy/.env dari .env.example dengan kunci AES-256 dan kata sandi DB acak. Tidak menimpa .env yang ada.
set -eu
cd "$(dirname "$0")"
if [ -e .env ]; then echo "gen-secrets: .env sudah ada; tidak ditimpa" >&2; exit 1; fi
if [ -e db.env ]; then echo "gen-secrets: db.env sudah ada; tidak ditimpa" >&2; exit 1; fi
command -v openssl >/dev/null || { echo "gen-secrets: butuh openssl" >&2; exit 1; }
# Nilai dibuat dulu ke variabel: dengan set -e, kegagalan openssl menghentikan skrip (di dalam argumen sed tidak).
admin_pw=$(openssl rand -hex 24); app_pw=$(openssl rand -hex 24); vault_pw=$(openssl rand -hex 24)
k_session=$(openssl rand -base64 32); k_storage=$(openssl rand -base64 32); k_vault=$(openssl rand -base64 32)
for v in "$admin_pw" "$app_pw" "$vault_pw" "$k_session" "$k_storage" "$k_vault"; do
  [ -n "$v" ] || { echo "gen-secrets: gagal membuat nilai acak" >&2; exit 1; }
done
umask 077
sed -e "s|^MM_DB_PASSWORD=.*|MM_DB_PASSWORD=$app_pw|" \
    -e "s|^MM_VAULT_DB_PASSWORD=.*|MM_VAULT_DB_PASSWORD=$vault_pw|" \
    -e "s|^MM_SESSION_KEY=.*|MM_SESSION_KEY=$k_session|" \
    -e "s|^MM_STORAGE_KEY=.*|MM_STORAGE_KEY=$k_storage|" \
    -e "s|^MM_VAULT_KEY=.*|MM_VAULT_KEY=$k_vault|" .env.example > .env
openssl rand -hex 18 > grafana-admin.pass  # login Grafana "admin" (profil monitoring)
# Grafana berjalan sebagai uid 472 dan membaca berkas ini lewat bind mount; tetap 600, hanya pemiliknya yang diganti.
chown 472 grafana-admin.pass 2>/dev/null || echo "gen-secrets: jalankan 'sudo chown 472 grafana-admin.pass' sebelum memakai profil monitoring" >&2
printf '# Hanya untuk layanan db (superuser Postgres). Jangan disalin ke .env.\nPOSTGRES_PASSWORD=%s\n' "$admin_pw" > db.env
echo "gen-secrets: .env, db.env, grafana-admin.pass dibuat (izin 600). Isi host, domain, SMTP; cadangkan MM_*_KEY di tempat terpisah."
