#!/usr/bin/env bash
# Gate untuk `aitk check`: test engine + typecheck & unit test UI. E2E tidak di sini (butuh browser, jalankan terpisah).
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
python3 "$root/scripts/check_brand.py"  # warna brand = tokens.json (T-ngs2)
(cd "$root/engine" && .venv/bin/pytest -q -x)
(cd "$root/ui/review-web" && npm run --silent typecheck && npm test --silent)
(cd "$root/ui/room-recorder" && npm run --silent typecheck && npm test --silent)
