#!/usr/bin/env python3
"""Gate warna brand (T-ngs2): tokens.json adalah satu-satunya sumber.

1. Hex brand lama (teal v0.3) tidak boleh muncul lagi di kode/aset.
2. Tempat yang belum bisa membaca token (ikon SVG, halaman tamu di engine) harus sama dengan tokens.json.
Path yang hilang = gagal, bukan dilewati.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RETIRED = re.compile(r"#(0f6e66|3cc7b6|f6f7f9)", re.I)  # tanpa \b: juga menangkap bentuk alpha #0f6e66cc
SCAN = ["ui/review-web/src", "ui/review-web/public", "ui/review-web/tests", "ui/review-web/index.html", "ui/review-web/vite.config.ts",
        "ui/room-recorder/src", "ui/room-recorder/public", "ui/room-recorder/tests", "ui/room-recorder/index.html",
        "ui/room-recorder/vite.config.ts", "ui/shared", "ui/design-system/components", "engine/src"]
SKIP_DIRS = {"generated", "node_modules", "__pycache__", "dist"}
TEXT = {".ts", ".tsx", ".css", ".html", ".svg", ".json", ".py", ".js", ".mjs", ".webmanifest"}

tokens = json.loads((ROOT / "ui/design-system/tokens.json").read_text())["color"]["tokens"]
brand = next(t["value"] for t in tokens if t["name"] == "brand")
errors: list[str] = []

for rel in SCAN:
    base = ROOT / rel
    if not base.exists():
        errors.append(f"path tidak ada: {rel} (perbarui daftar SCAN)")
        continue
    files = [base] if base.is_file() else [p for p in base.rglob("*") if p.is_file() and not SKIP_DIRS & set(p.relative_to(ROOT).parts)]
    for f in files:
        if f.suffix not in TEXT:
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if RETIRED.search(line):
                errors.append(f"{f.relative_to(ROOT)}:{n}: warna brand lama: {line.strip()[:120]}")

expected = {
    "ui/review-web/public/icon.svg": [f'fill="{brand["light"]}"'],
    "ui/room-recorder/public/icon.svg": [f'fill="{brand["light"]}"'],
    "engine/src/mindminutes_engine/api/guest.py": [f"--brand:{brand['light']}", f"--brand:{brand['dark']}"],
}
for rel, needles in expected.items():
    text = (ROOT / rel).read_text(encoding="utf-8").lower()
    errors += [f"{rel}: tidak sama dengan tokens.json (cari {s})" for s in needles if s.lower() not in text]

if errors:
    print("check_brand: " + "\n  ".join(["gagal"] + errors), file=sys.stderr)
    sys.exit(1)
