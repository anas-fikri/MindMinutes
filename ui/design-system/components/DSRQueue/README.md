# DSRQueue + SlaBadge + SlaSummary

Antrean permintaan hak subjek data untuk DPO, urut tenggat terdekat (§4.21). Tenggat bawaan 3×24 jam.

| SlaBadge | Kondisi |
|---|---|
| `mm-sla--overdue` | lewat tenggat, belum selesai ("Terlambat 5 jam") |
| `mm-sla--soon` | sisa ≤24 jam |
| `mm-sla--ok` | sisa >24 jam |
| `mm-sla--done` | selesai/ditolak |

Selesai/Tolak **wajib** jawaban untuk pemohon; jawaban tampil di Privasi Saya pemohon. Isi permintaan hanya untuk peran `dpo` (bukan admin).
