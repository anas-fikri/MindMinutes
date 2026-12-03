#!/usr/bin/env bash
# Gate untuk `aitk check`: test engine + typecheck & unit test UI. E2E tidak di sini (butuh browser, jalankan terpisah).
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
python3 "$root/scripts/check_brand.py"  # warna brand = tokens.json (T-ngs2)
# Tes engine harus berjalan di versi Python image produksi: beda minor (3.12 vs 3.13) pernah meloloskan bug yang
# hanya muncul di container (Thread._stop tertimpa, T-z603).
want=$(sed -n 's/^FROM python:\([0-9.]*\)-.*/\1/p' "$root/deploy/engine.Dockerfile" | tail -1)
have=$("$root/engine/.venv/bin/python" -c 'import sys; print("%d.%d" % sys.version_info[:2])')
[ "$want" = "$have" ] || { echo "check: engine/.venv Python $have, image produksi $want; buat ulang: python$want -m venv engine/.venv && engine/.venv/bin/pip install -e 'engine[dev]'" >&2; exit 1; }
(cd "$root/engine" && .venv/bin/pytest -q -x)
(cd "$root/ui/review-web" && npm run --silent typecheck && npm test --silent)
(cd "$root/ui/room-recorder" && npm run --silent typecheck && npm test --silent)
