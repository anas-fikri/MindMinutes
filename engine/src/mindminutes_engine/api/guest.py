"""Halaman persetujuan tamu (publik, tanpa login) — dibuka dari QR di perekam ruang rapat.

Kode 6 karakter berlaku 15 menit = kapabilitas sekali pakai untuk SATU peserta di SATU rapat.
Dua pilihan berbobot setara; tidak ada pra-centang (Ps. 20–22).
"""
from __future__ import annotations

from datetime import timezone
from html import escape

from fastapi import APIRouter, Depends, Form
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from .. import audit
from ..consent import RECORDING, grant
from ..models import GuestLink, Meeting, utcnow
from .deps import get_db

router = APIRouter()

STYLE = """
:root{color-scheme:light dark;--bg:#ffffff;--ink:#14171f;--muted:#4a5160;--line:#7e8592;--tint:#eeeafb;--brand:#0f6e66}
@media (prefers-color-scheme:dark){:root{--bg:#0f1218;--ink:#eceef2;--muted:#a9b0bd;--line:#6b7383;--tint:#231d3d;--brand:#3cc7b6}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:520px;margin:0 auto;padding:24px 16px}h1{font-size:24px;line-height:1.25;margin:0 0 8px}
.card{background:var(--tint);border-radius:12px;padding:16px;margin:16px 0}dl{display:grid;grid-template-columns:max-content 1fr;gap:4px 12px;margin:0}
dt{color:var(--muted)}dd{margin:0}.choices{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:20px}
button{min-height:48px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--ink);font:600 16px system-ui,sans-serif;cursor:pointer}
button:focus-visible{outline:2px solid var(--brand);outline-offset:2px}p.small{color:var(--muted);font-size:14px}
"""


def _page(title: str, body: str, status: int = 200) -> HTMLResponse:
    html = f"""<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>{escape(title)}</title><style>{STYLE}</style></head><body><main>{body}</main></body></html>"""
    return HTMLResponse(html, status_code=status, headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY",
                                                           "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'"})


def _valid(s: Session, code: str) -> GuestLink | None:
    link = s.get(GuestLink, code.upper()[:16])
    if link is None:
        return None
    exp = link.expires_at if link.expires_at.tzinfo else link.expires_at.replace(tzinfo=timezone.utc)
    return link if exp > utcnow() else None


@router.get("/s/{code}", response_class=HTMLResponse)
def consent_page(code: str, s: Session = Depends(get_db)):
    link = _valid(s, code)
    if link is None:
        return _page("Tautan tidak berlaku", "<h1>Tautan tidak berlaku</h1><p>Minta notulis membuat kode QR baru.</p>", 410)
    m = s.get(Meeting, link.meeting_id)
    assert m is not None
    p = next(x for x in m.participants if x.id == link.participant_id)
    body = f"""
<h1>Rapat ini akan direkam untuk notulen</h1>
<p>Halo {escape(p.display_name)}, Anda diundang ke <b>{escape(m.title)}</b>.</p>
<div class="card"><dl>
<dt>Tujuan</dt><dd>Membuat notulen rapat (keputusan &amp; tugas)</dd>
<dt>Diproses</dt><dd>Di server internal perusahaan, tanpa internet, tanpa AI generatif</dd>
<dt>Suara Anda</dt><dd><b>Tidak</b> dipakai untuk mengenali identitas Anda (tanpa sidik suara)</dd>
<dt>Retensi</dt><dd>Audio dihapus otomatis setelah {m.retention_days_audio} hari</dd>
<dt>Hak Anda</dt><dd>Menolak tanpa konsekuensi. Bila menolak, rapat memakai catatan manual tanpa rekaman.</dd>
</dl></div>
<form method="post" class="choices">
<button type="submit" name="decision" value="declined">Tidak setuju</button>
<button type="submit" name="decision" value="granted">Setuju direkam</button>
</form>
<p class="small">Pemberitahuan {escape(m.notice_version)} · Pilihan Anda dicatat sebagai bukti persetujuan.</p>"""
    return _page("Persetujuan rekaman rapat", body)


@router.post("/s/{code}", response_class=HTMLResponse)
def consent_decide(code: str, decision: str = Form(...), s: Session = Depends(get_db)):
    link = _valid(s, code)
    if link is None or decision not in ("granted", "declined"):
        return _page("Tautan tidak berlaku", "<h1>Tautan tidak berlaku</h1><p>Minta notulis membuat kode QR baru.</p>", 410)
    m = s.get(Meeting, link.meeting_id)
    assert m is not None
    p = next(x for x in m.participants if x.id == link.participant_id)
    grant(s, p, m, RECORDING, decision == "granted", "qr", f"guestlink:{link.code}")
    link.used_at = utcnow()
    audit.record(s, f"guest:{p.id}", "consent.qr_decision", f"participant:{p.id}", meeting=m.id, granted=decision == "granted")
    msg = "Terima kasih. Persetujuan Anda tercatat." if decision == "granted" else "Terima kasih. Rapat tidak akan merekam suara Anda; notulis memakai catatan manual."
    return _page("Tercatat", f"<h1>{msg}</h1><p class='small'>Anda boleh menutup halaman ini.</p>")
