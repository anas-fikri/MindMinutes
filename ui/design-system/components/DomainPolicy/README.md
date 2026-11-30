# DomainPolicy

Admin membatasi siapa yang boleh daftar (§4.19). Domain dicocokkan **persis** oleh engine: `contoh.co.id` tidak mencakup `sub.contoh.co.id` atau `contoh.co.id.evil.com`.

- `mm-tokenlist`: chip domain + tombol hapus berlabel ("Hapus domain contoh.co.id").
- Kebijakan pendaftaran (radio): Terbuka untuk domain diizinkan · Hanya yang ada di direktori · Ditutup.
- Peringatan bila kebijakan "Terbuka" tapi daftar domain kosong.
