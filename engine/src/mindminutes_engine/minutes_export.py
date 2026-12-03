"""Ekspor notulen terbit ke DOCX (bisa diedit) dan PDF (arsip), selalu dari snapshot versi tertentu, bukan dari draf.

Isi kedua format sama: judul, waktu (zona MM_TIMEZONE), ruang, peserta, versi + penerbit, catatan koreksi, agenda,
keputusan, tugas (PIC, tenggat), catatan. Semua lokal, tanpa layanan luar.
PDF memakai Helvetica bawaan (WinAnsi); karakter di luar itu (mis. emoji) diganti "?". Untuk Unicode penuh,
arahkan MM_PDF_FONT ke berkas .ttf di server (mis. IBM Plex Sans atau DejaVu Sans).
"""
from __future__ import annotations

import io
import logging
import re
import unicodedata
from urllib.parse import quote
from datetime import date, datetime
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
log = logging.getLogger(__name__)
# Karakter yang tidak sah di XML (DOCX menolaknya): kontrol C0 selain tab/baris baru, dan NUL.
# \x0b (baris baru manual Word) dan \x0c (pemisah halaman) diganti baris baru agar kata tidak menempel.
_XML_INVALID = re.compile("[\x00-\x08\x0e-\x1f\ufffe\uffff]")


def _clean(s: str) -> str:
    return _XML_INVALID.sub("", s.replace("\x0b", "\n").replace("\x0c", "\n"))


def _when(iso: str, tz: str) -> str:
    d = datetime.fromisoformat(iso)
    d = (d if d.tzinfo else d.replace(tzinfo=ZoneInfo("UTC"))).astimezone(ZoneInfo(tz))
    label = {"Asia/Jakarta": "WIB", "Asia/Makassar": "WITA", "Asia/Jayapura": "WIT"}.get(tz, tz)
    return f"{HARI[d.weekday()]}, {d.day} {BULAN[d.month - 1]} {d.year}, {d:%H.%M} {label}"


def _day(iso: str | None) -> str:
    if not iso:
        return "—"
    d = date.fromisoformat(iso[:10])
    return f"{d.day} {BULAN[d.month - 1]} {d.year}"


def filename(snapshot: dict, version: int, ext: str) -> str:
    ascii_title = unicodedata.normalize("NFKD", snapshot.get("title", "notulen")).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")[:60].strip("-") or "rapat"
    return f"notulen-{slug}-v{version}.{ext}"


def content_disposition(snapshot: dict, version: int, ext: str) -> str:
    """Nama ASCII aman untuk semua klien + filename* (RFC 5987) agar judul non-ASCII tetap utuh."""
    title = re.sub(r"[\x00-\x1f\x7f/\\]+", " ", _clean(snapshot.get("title", "notulen"))).strip()[:80] or "rapat"
    return f'attachment; filename="{filename(snapshot, version, ext)}"; filename*=UTF-8\'\'{quote(f"notulen-{title}-v{version}.{ext}", safe="")}'


def _content(snapshot: dict, version: int, published_at: datetime, tz: str) -> dict:
    """Bagian-bagian dokumen sebagai teks polos; dipakai kedua format agar isinya tidak berbeda."""
    snapshot = _clean_tree(snapshot)
    meta = [
        ("Waktu", _when(snapshot["startsAt"], tz)),
        ("Ruang", snapshot.get("roomName", "")),
        ("Peserta", ", ".join(snapshot.get("participants", [])) or "—"),
        ("Versi", f"Versi {version}, diterbitkan {snapshot.get('publishedBy', '')}, {_when(published_at.isoformat(), tz)}"),
    ]
    correction = (f"Koreksi dari versi {snapshot.get('previousVersion')}: {snapshot['correctionNote']}"
                  if snapshot.get("correctionNote") else None)
    return {
        "title": snapshot.get("title", "Notulen"), "meta": meta, "correction": correction,
        "agenda": snapshot.get("agenda", []),
        "decisions": [d["text"] for d in snapshot.get("decisions", [])],
        "actions": [(a["text"], a.get("owner") or "—", _day(a.get("due"))) for a in snapshot.get("actions", [])],
        "notes": snapshot.get("notes") or "",
        "footer": f"Diekspor dari MindMinutes. Versi {version} dari notulen ini; versi lain bisa dilihat di aplikasi.",
    }


def _clean_tree(v):
    if isinstance(v, str):
        return _clean(v)
    if isinstance(v, list):
        return [_clean_tree(x) for x in v]
    if isinstance(v, dict):
        return {k: _clean_tree(x) for k, x in v.items()}
    return v


def to_docx(snapshot: dict, version: int, published_at: datetime, tz: str) -> bytes:
    from docx import Document

    c = _content(snapshot, version, published_at, tz)
    doc = Document()
    props = doc.core_properties
    props.title, props.author, props.last_modified_by, props.comments = c["title"], "MindMinutes", "MindMinutes", ""
    doc.add_heading(c["title"], level=0)
    for label, value in c["meta"]:
        p = doc.add_paragraph()
        p.add_run(f"{label}: ").bold = True
        p.add_run(value)
    if c["correction"]:
        doc.add_paragraph(c["correction"]).runs[0].italic = True
    if c["agenda"]:
        doc.add_heading("Agenda", level=1)
        for a in c["agenda"]:
            doc.add_paragraph(a, style="List Bullet")
    doc.add_heading("Keputusan", level=1)
    for d in c["decisions"]:
        doc.add_paragraph(d, style="List Number")
    if not c["decisions"]:
        doc.add_paragraph("Tidak ada keputusan.")
    doc.add_heading("Tugas", level=1)
    if c["actions"]:
        table = doc.add_table(rows=1, cols=3)
        table.style = "Table Grid"
        for cell, head in zip(table.rows[0].cells, ("Tugas", "PIC", "Tenggat")):
            cell.text = ""
            cell.paragraphs[0].add_run(head).bold = True
        for row in c["actions"]:
            for cell, value in zip(table.add_row().cells, row):
                cell.text = value
    else:
        doc.add_paragraph("Tidak ada tugas.")
    if c["notes"]:
        doc.add_heading("Catatan", level=1)
        doc.add_paragraph(c["notes"])
    from docx.shared import Pt
    doc.add_paragraph(c["footer"]).runs[0].font.size = Pt(9)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


_registered: dict[str, bool] = {}


def _pdf_font(path: str) -> tuple[str, str, bool]:
    """(biasa, tebal, unicode penuh?). TTF didaftarkan sekali per proses; path salah -> Helvetica + log, bukan 500."""
    if path and path not in _registered:
        try:
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            pdfmetrics.registerFont(TTFont("MMSans", path))
            _registered[path] = True
        except Exception as e:  # berkas tidak ada/rusak: ekspor tetap jalan dengan font bawaan
            log.warning("MM_PDF_FONT=%s tidak bisa dipakai (%s); ekspor PDF memakai Helvetica", path, e)
            _registered[path] = False
    if path and _registered.get(path):
        return "MMSans", "MMSans", True  # satu berkas TTF: judul tebal memakai ukuran, bukan bobot
    return "Helvetica", "Helvetica-Bold", False


def to_pdf(snapshot: dict, version: int, published_at: datetime, tz: str, font_path: str = "") -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    c = _content(snapshot, version, published_at, tz)
    regular, bold, unicode_ok = _pdf_font(font_path)

    def t(s: str) -> str:  # teks aman untuk Paragraph (markup mini XML) + font bawaan WinAnsi
        s = escape(s)
        return s if unicode_ok else s.encode("cp1252", "replace").decode("cp1252")

    body = ParagraphStyle("body", fontName=regular, fontSize=10.5, leading=15)
    small = ParagraphStyle("small", parent=body, fontSize=9, leading=12, textColor=colors.HexColor("#4a5160"))
    h1 = ParagraphStyle("h1", parent=body, fontName=bold, fontSize=18, leading=24, spaceAfter=6)
    h2 = ParagraphStyle("h2", parent=body, fontName=bold, fontSize=12.5, leading=18, spaceBefore=10, spaceAfter=4)

    story = [Paragraph(t(c["title"]), h1)]
    story += [Paragraph(f'<font name="{bold}">{t(label)}:</font> {t(value)}', body) for label, value in c["meta"]]
    if c["correction"]:
        story += [Spacer(1, 4), Paragraph(t(c["correction"]), body)]
    if c["agenda"]:
        story += [Paragraph("Agenda", h2), ListFlowable([ListItem(Paragraph(t(a), body)) for a in c["agenda"]], bulletType="bullet")]
    story.append(Paragraph("Keputusan", h2))
    story.append(ListFlowable([ListItem(Paragraph(t(d), body)) for d in c["decisions"]], bulletType="1", bulletFormat="%s.")
                 if c["decisions"] else Paragraph("Tidak ada keputusan.", body))
    story.append(Paragraph("Tugas", h2))
    if c["actions"]:
        rows = [[Paragraph(f'<font name="{bold}">{h}</font>', body) for h in ("Tugas", "PIC", "Tenggat")]]
        rows += [[Paragraph(t(v), body) for v in row] for row in c["actions"]]
        # splitInRow: baris yang lebih tinggi dari satu halaman (tugas panjang) dipecah, bukan LayoutError
        table = Table(rows, colWidths=[88 * mm, 44 * mm, 38 * mm], repeatRows=1, splitInRow=1)
        table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#7e8592")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.append(table)
    else:
        story.append(Paragraph("Tidak ada tugas.", body))
    if c["notes"]:
        # satu Paragraph per baris: memecah satu Paragraph raksasa per halaman berbiaya kuadratik
        story += [Paragraph("Catatan", h2)] + [Paragraph(t(line) or "&nbsp;", body) for line in c["notes"].split("\n")]
    story += [Spacer(1, 12), Paragraph(t(c["footer"]), small)]

    out = io.BytesIO()
    SimpleDocTemplate(out, pagesize=A4, title=c["title"], author="MindMinutes", creator="MindMinutes",
                      leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm).build(story)
    return out.getvalue()
