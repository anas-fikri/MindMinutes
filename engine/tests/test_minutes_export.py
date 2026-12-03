"""Ekspor notulen terbit ke PDF/DOCX dari snapshot (bukan dari draf)."""
import io

from docx import Document

from .test_minutes_correction import _audit, _publish_v1
from .test_review_api import M, rv  # noqa: F401  (fixture rv dipakai lewat nama)


def _docx_text(raw: bytes) -> str:
    d = Document(io.BytesIO(raw))
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        parts += [c.text for row in t.rows for c in row.cells]
    return "\n".join(parts)


def test_export_docx_and_pdf_from_snapshot(rv):
    r = rv("u-rina")
    assert r.get(f"{M}/minutes/export", params={"format": "docx"}).status_code == 404  # belum terbit
    _publish_v1(r)
    budi = rv("u-budi")

    res = budi.get(f"{M}/minutes/export", params={"format": "docx"})
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert 'filename="notulen-rapat-operasional-hub-surabaya-kemarin-v1.docx"' in res.headers["content-disposition"]
    assert res.headers["cache-control"] == "no-store"
    text = _docx_text(res.content)
    for needle in ("Rapat Operasional Hub Surabaya (kemarin)", "Ruang Merapi", "Rina Wulandari", "Keputusan", "Tugas", "Andi Pratama", "Versi 1"):
        assert needle in text, needle
    assert "Setuju." not in text  # kandidat yang diabaikan tidak ikut

    pdf = budi.get(f"{M}/minutes/export", params={"format": "pdf"})
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-") and b"Andi Pratama" in _pdf_text(pdf.content)  # teks isi, bukan metadata

    assert [d["format"] for d in _audit("minutes.exported")] == ["docx", "pdf"]
    log = budi.get("/v1/privacy/access-log").json()
    assert any(e["action"] == "minutes.exported" and e["detail"].get("version") == 1 for e in log)


def test_export_version_and_correction_note(rv):
    r = rv("u-rina")
    _publish_v1(r)
    r.post(f"{M}/reopen")
    r.post(f"{M}/publish", json={"correctionNote": "Tanggal evaluasi armada salah tulis."})
    v2 = _docx_text(r.get(f"{M}/minutes/export", params={"format": "docx"}).content)
    assert "Versi 2" in v2 and "Tanggal evaluasi armada salah tulis." in v2
    v1 = r.get(f"{M}/minutes/export", params={"format": "docx", "version": 1})
    assert "Versi 1" in _docx_text(v1.content) and "-v1.docx" in v1.headers["content-disposition"]
    assert r.get(f"{M}/minutes/export", params={"format": "docx", "version": 7}).status_code == 404


def test_export_acl_and_format(rv):
    r = rv("u-rina")
    _publish_v1(r)
    assert rv("u-dewi").get(f"{M}/minutes/export", params={"format": "pdf"}).status_code == 403
    assert r.get(f"{M}/minutes/export", params={"format": "xlsx"}).status_code == 422
    assert _audit("minutes.exported") == []  # yang ditolak tidak tercatat sebagai ekspor


# --- masukan ekstrem dalam batas skema (task 5000, catatan 20000 karakter) ---------------------------------------------
def _snap(**kw):
    base = {"title": "Rapat Uji", "startsAt": "2026-12-01T02:00:00+00:00", "roomName": "Ruang A", "participants": ["Rina"],
            "agenda": [], "decisions": [], "actions": [], "notes": "", "publishedBy": "Rina"}
    return {**base, **kw}


def _pdf_text(raw: bytes) -> bytes:
    """Gabungan content stream PDF (didekompresi bila perlu) untuk mencari teks isi, bukan metadata."""
    import base64
    import re
    import zlib
    out = b""
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", raw, re.S):
        data = m.group(1).strip()
        try:  # reportlab: /ASCII85Decode lalu /FlateDecode
            data = zlib.decompress(base64.a85decode(data.removesuffix(b"~>"), adobe=False))
        except (ValueError, zlib.error):
            pass
        out += data
    return out


def test_pdf_body_text_and_long_inputs():
    import time
    from datetime import datetime, timezone

    from mindminutes_engine import minutes_export as mx
    at = datetime(2026, 12, 3, tzinfo=timezone.utc)
    long_task = " ".join(["periksa"] * 700)[:5000]
    pdf = mx.to_pdf(_snap(actions=[{"text": long_task, "owner": "Andi Pratama", "due": "2026-12-04"}]), 1, at, "Asia/Jakarta")
    assert b"Andi Pratama" in _pdf_text(pdf)  # teks isi (bukan judul di metadata)

    notes = "\n".join(["x"] * 10000)  # 19.999 karakter (batas skema 20.000), 10.000 baris: kasus terburuk
    t0 = time.monotonic()
    mx.to_pdf(_snap(notes=notes), 1, at, "Asia/Jakarta")
    assert time.monotonic() - t0 < 5  # kode lama (satu Paragraph) ~74 dtk untuk input ini; kini < 1 dtk


def test_docx_strips_xml_invalid_control_chars():
    from datetime import datetime, timezone

    from mindminutes_engine import minutes_export as mx
    raw = mx.to_docx(_snap(notes="tempel dari Word\x0bbaris\x00 berikut", title="Rapat\x0c Uji"), 1, datetime(2026, 12, 3, tzinfo=timezone.utc), "Asia/Jakarta")
    assert "tempel dari Word\nbaris berikut" in _docx_text(raw)  # \x0b = baris baru manual Word, NUL dibuang


def test_missing_pdf_font_falls_back(caplog):
    from datetime import datetime, timezone

    from mindminutes_engine import minutes_export as mx
    pdf = mx.to_pdf(_snap(), 1, datetime(2026, 12, 3, tzinfo=timezone.utc), "Asia/Jakarta", "/tidak/ada/font.ttf")
    assert pdf.startswith(b"%PDF-") and "MM_PDF_FONT" in caplog.text


def test_filename_keeps_unicode_title(rv):
    from mindminutes_engine import minutes_export as mx
    assert mx.content_disposition({"title": "Rapat Ñandú"}, 2, "pdf") == \
        "attachment; filename=\"notulen-rapat-nandu-v2.pdf\"; filename*=UTF-8''notulen-Rapat%20%C3%91and%C3%BA-v2.pdf"
