#!/bin/sh
# Membuat deploy/.env dari .env.example dengan kunci AES-256 dan kata sandi DB acak. Tidak menimpa .env yang ada.
set -eu
cd "$(dirname "$0")"
if [ -e .env ]; then echo "gen-secrets: .env sudah ada; tidak ditimpa" >&2; exit 1; fi
key() { openssl rand -base64 32; }
pw() { openssl rand -hex 24; }
umask 077
sed -e "s|^MM_DB_ADMIN_PASSWORD=.*|MM_DB_ADMIN_PASSWORD=$(pw)|" \
    -e "s|^MM_DB_PASSWORD=.*|MM_DB_PASSWORD=$(pw)|" \
    -e "s|^MM_VAULT_DB_PASSWORD=.*|MM_VAULT_DB_PASSWORD=$(pw)|" \
    -e "s|^MM_SESSION_KEY=.*|MM_SESSION_KEY=$(key)|" \
    -e "s|^MM_STORAGE_KEY=.*|MM_STORAGE_KEY=$(key)|" \
    -e "s|^MM_VAULT_KEY=.*|MM_VAULT_KEY=$(key)|" .env.example > .env
echo "gen-secrets: .env dibuat (izin 600). Isi host, domain, SMTP; cadangkan MM_*_KEY di tempat terpisah."
