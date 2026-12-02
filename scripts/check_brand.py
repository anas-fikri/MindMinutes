#!/usr/bin/env python3
"""Gate warna brand (T-ngs2): tokens.json adalah satu-satunya sumber.

1. Hex brand lama (teal v0.3) tidak boleh muncul lagi di kode/aset.
2. Tempat yang belum bisa membaca token (ikon SVG/PNG, halaman tamu di engine) harus sama dengan tokens.json.
Path yang hilang = gagal, bukan dilewati.
"""
import json
import re
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RETIRED = re.compile(r"#(0f6e66|3cc7b6|f6f7f9)", re.I)  # tanpa \b: juga menangkap bentuk alpha #0f6e66cc
SCAN = ["ui/review-web/src", "ui/review-web/public", "ui/review-web/tests", "ui/review-web/index.html", "ui/review-web/vite.config.ts",
        "ui/room-recorder/src", "ui/room-recorder/public", "ui/room-recorder/tests", "ui/room-recorder/index.html",
        "ui/room-recorder/vite.config.ts", "ui/shared", "ui/design-system/components", "engine/src"]
SKIP_DIRS = {"generated", "node_modules", "__pycache__", "dist"}
TEXT = {".ts", ".tsx", ".mts", ".js", ".jsx", ".mjs", ".cjs", ".css", ".scss", ".html", ".svg", ".json", ".py", ".md", ".webmanifest"}
errors: list[str] = []


def fail(msg: str) -> None:
    print(f"check_brand: gagal\n  {msg}", file=sys.stderr)
    sys.exit(1)


def read(f: Path) -> str | None:
    try:
        return f.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        errors.append(f"{f.relative_to(ROOT)}: bukan UTF-8, tidak bisa diperiksa")
        return None


def png_pixel(path: Path, x: int, y: int) -> tuple[int, int, tuple[int, ...]]:
    """(lebar, tinggi, RGBA piksel) dari PNG 8-bit RGB/RGBA tanpa interlace (cukup untuk ikon yang kita render sendiri)."""
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("bukan PNG")
    pos, idat, ihdr = 8, b"", None
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    if not ihdr or ihdr[2] != 8 or ihdr[3] not in (2, 6) or ihdr[6] != 0:
        raise ValueError(f"format PNG tidak didukung: {ihdr}")
    width, height, bpp = ihdr[0], ihdr[1], 3 if ihdr[3] == 2 else 4
    raw, stride, prev = zlib.decompress(idat), width * bpp, bytearray(width * bpp)
    for row in range(y + 1):
        ftype, line = raw[row * (stride + 1)], bytearray(raw[row * (stride + 1) + 1:(row + 1) * (stride + 1)])
        for i in range(stride):
            a, b, c = (line[i - bpp] if i >= bpp else 0), prev[i], (prev[i - bpp] if i >= bpp else 0)
            pred = (0, a, b, (a + b) // 2, a + b - c)[ftype]
            if ftype == 4:
                pa, pb, pc = abs(pred - a), abs(pred - b), abs(pred - c)
                pred = a if pa <= pb and pa <= pc else b if pb <= pc else c
            line[i] = (line[i] + pred) & 0xFF
        prev = line
    px = tuple(prev[x * bpp:(x + 1) * bpp])
    return width, height, px if bpp == 4 else px + (255,)


tokens = {t["name"]: t["value"] for t in json.loads((ROOT / "ui/design-system/tokens.json").read_text())["color"]["tokens"]}
brand = tokens.get("brand")
HEX6 = re.compile(r"#[0-9a-fA-F]{6}")
if not isinstance(brand, dict) or not all(isinstance(brand.get(k), str) and HEX6.fullmatch(brand[k]) for k in ("light", "dark")):
    fail("tokens.json: token 'brand' harus ada dengan light dan dark berupa hex 6 digit (#rrggbb)")
light, dark = brand["light"].lower(), brand["dark"].lower()

for rel in SCAN:
    base = ROOT / rel
    if not base.exists():
        errors.append(f"path tidak ada: {rel} (perbarui daftar SCAN)")
        continue
    files = [base] if base.is_file() else [p for p in base.rglob("*") if p.is_file() and not SKIP_DIRS & set(p.relative_to(ROOT).parts)]
    for f in files:
        if f.suffix.lower() not in TEXT or (text := read(f)) is None:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if RETIRED.search(line):
                errors.append(f"{f.relative_to(ROOT)}:{n}: warna brand lama: {line.strip()[:120]}")

# Nilai per tempat, diikat ke bloknya: rect latar ikon; :root terang vs media gelap di halaman tamu.
BG_RECT = re.compile(r'<rect width="512" height="512"[^>]*fill="(#[0-9a-f]{6})"', re.I)
for app in ("review-web", "room-recorder"):
    rel = f"ui/{app}/public/icon.svg"
    m = BG_RECT.search((ROOT / rel).read_text(encoding="utf-8"))
    if not m or m.group(1).lower() != light:
        errors.append(f"{rel}: latar ikon {m.group(1) if m else '(tidak ditemukan)'}, harus {light}")
guest = (ROOT / "engine/src/mindminutes_engine/api/guest.py").read_text(encoding="utf-8").lower()
g_light = re.search(r"\n:root\{[^}]*--brand:(#[0-9a-f]{6})", guest)
g_dark = re.search(r"@media \(prefers-color-scheme:dark\)\{:root\{[^}]*--brand:(#[0-9a-f]{6})", guest)
for label, m, want in (("terang", g_light, light), ("gelap", g_dark, dark)):
    if not m or m.group(1) != want:
        errors.append(f"engine/.../guest.py: --brand tema {label} {m.group(1) if m else '(tidak ditemukan)'}, harus {want}")

# PNG di-render dari SVG; titik tengah atas berada di latar (jauh dari sudut membulat).
want_rgb = tuple(int(light[i:i + 2], 16) for i in (1, 3, 5))
for size in (192, 512):
    rel = f"ui/room-recorder/public/icon-{size}.png"
    try:
        w, h, px = png_pixel(ROOT / rel, size // 2, round(size * 0.04))
    except (ValueError, zlib.error, struct.error, IndexError) as e:
        errors.append(f"{rel}: tidak bisa dibaca ({e})")
        continue
    if (w, h) != (size, size):
        errors.append(f"{rel}: ukuran {w}x{h}, manifest menyatakan {size}x{size}")
    elif px[3] != 255 or any(abs(p - c) > 2 for p, c in zip(px[:3], want_rgb)):
        errors.append(f"{rel}: latar rgba{px}, harus rgb{want_rgb} ({light}) dan opak; render ulang dari icon.svg")

if errors:
    fail("\n  ".join(errors))
