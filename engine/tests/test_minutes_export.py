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
    assert pdf.content.startswith(b"%PDF-") and b"Rapat Operasional Hub Surabaya" in pdf.content  # teks bisa dicari (tanpa kompresi)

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
