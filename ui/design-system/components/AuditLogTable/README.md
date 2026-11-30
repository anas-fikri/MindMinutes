# AuditLogTable (DataTable)

Log audit berantai hash untuk DPO (§4.22). **Hanya baca**: tidak ada aksi hapus/edit di UI mana pun.

- `mm-table` di dalam `mm-table-wrap` (`tabindex="0"`, `role="region"`, `aria-label`) supaya bisa digulir dengan keyboard.
- Filter aksi/pelaku/tanggal; paginasi kursor "Muat lebih banyak".
- Tombol **Periksa integritas** → `mm-banner--ok` "Rantai audit utuh (N catatan)" atau `mm-banner--err` "Rusak mulai catatan #id".
