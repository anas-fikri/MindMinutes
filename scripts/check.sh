#!/usr/bin/env bash
# Gate untuk `aitk check`: test engine + typecheck & unit test UI. E2E tidak di sini (butuh browser, jalankan terpisah).
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
# Warna brand lama (teal v0.3) tidak boleh muncul lagi; brand kini dari ui/design-system/tokens.json (T-ngs2).
# Teal yang sah hanya token pembicara spk-5, dipakai lewat var(--spk-5), jadi tokens.json & CSS hasil generate dikecualikan.
if grep -rniE '#(0f6e66|3cc7b6|f6f7f9)\b' "$root"/ui/*/src "$root"/ui/*/public "$root"/ui/*/index.html "$root"/ui/*/vite.config.ts \
     "$root/ui/design-system/components" "$root/engine/src" --exclude-dir=generated --exclude-dir=__pycache__; then
  echo "check: warna brand lama ditemukan (lihat di atas); pakai token design system v0.4" >&2; exit 1
fi
(cd "$root/engine" && .venv/bin/pytest -q -x)
(cd "$root/ui/review-web" && npm run --silent typecheck && npm test --silent)
(cd "$root/ui/room-recorder" && npm run --silent typecheck && npm test --silent)
