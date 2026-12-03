#!/bin/sh
# Dijalankan sekali saat volume PostgreSQL baru dibuat. Dua role aplikasi, bukan superuser, masing-masing hanya pemilik
# database-nya: mm (data rapat) dan mm_vault (sidik suara biometrik). mm tidak bisa membuka mm_vault, dan sebaliknya.
set -eu
psql -v ON_ERROR_STOP=1 -v app_pw="$APP_DB_PASSWORD" -v vault_pw="$VAULT_DB_PASSWORD" --username "$POSTGRES_USER" --dbname postgres <<'SQL'
CREATE ROLE mm LOGIN PASSWORD :'app_pw' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE ROLE mm_vault LOGIN PASSWORD :'vault_pw' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE DATABASE mm OWNER mm;
CREATE DATABASE mm_vault OWNER mm_vault;
REVOKE ALL ON DATABASE mm FROM PUBLIC;
REVOKE ALL ON DATABASE mm_vault FROM PUBLIC;
SQL
