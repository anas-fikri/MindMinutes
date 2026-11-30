# CandidateCard

Kartu kandidat keputusan/tugas dari rule engine di template MoM. Selalu menampilkan **alasan** (pola yang cocok) dan butuh konfirmasi manusia.

| Prop | Tipe | Keterangan |
|---|---|---|
| `kind` | `decision` · `action` | — |
| `origin` | `bookmark` · `rule` · `manual` · `local_ai` | `bookmark` tampil di atas (latar `brand-tint`). `rule` bergaya saran (putus-putus). `local_ai` memakai penanda AI. |
| `quote` | string | Kutipan segmen sumber, bisa diedit jadi kalimat MoM |
| `owner` | `{name, source: 'speaker'\|'mentioned'}` | PIC dari aturan: orang pertama = pembicara, disapa nama = orang yang disebut |
| `due` | date + `due_source: parsed\|manual` | Dari parser tanggal ID/EN (relatif ke tanggal rapat) |
| `matchedRules` | string[] | Ditampilkan sebagai "Cocok: ‘nanti saya’ · ‘Jumat’" |

**State:** saran → dikonfirmasi (garis kiri `success`) / diedit / diabaikan. Tidak ada kandidat yang terbit tanpa konfirmasi.

| ✅ Lakukan | ❌ Jangan |
|---|---|
| Tunjukkan kenapa sesuatu jadi kandidat | Menampilkan kandidat aturan dengan ikon sparkles |
| Biarkan PIC & tenggat diedit di kartu | Mengisi PIC "kita" otomatis |
