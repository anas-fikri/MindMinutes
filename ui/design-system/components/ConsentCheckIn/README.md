# ConsentCheckIn

Check-in persetujuan semua peserta yang hadir sebelum rekaman dimulai. Ini menerapkan D-003: rekam hanya bila semua setuju, kalau tidak, Catatan Manual.

**Kapan dipakai:** layar pertama RoomRecorder setelah notulis memilih rapat, dan check-in mini untuk peserta yang datang terlambat.

| Prop | Tipe | Keterangan |
|---|---|---|
| `participants` | `{id, name, kind: 'employee'\|'guest', present, consent: 'granted'\|'pending'\|'declined'}[]` | Dari undangan kalendar + tamu tambahan |
| `channels` | `('app'\|'qr'\|'verbal_recorded')[]` | Kanal persetujuan yang tersedia |
| `onStart` | `(mode: 'recorded'\|'manual_notes') => void` | Mode **ditentukan engine** (409 bila ada yang belum setuju) |

**Perilaku:**
- Semua `granted` → **Mulai rekam** aktif.
- Ada `pending` → tombol rekam nonaktif. QR + persetujuan lisan ditawarkan.
- Ada `declined` → tombol utama jadi **Mulai Catatan Manual**. Layar ruangan hanya menampilkan jumlah, bukan siapa yang menolak.
- Peserta terlambat saat merekam → rekaman otomatis dijeda sampai statusnya `granted`.

**Persetujuan lisan terekam:** teks dibacakan notulis, klip ±10 detik disimpan sebagai bukti (`ConsentRecord.channel = verbal_recorded`), terpisah dari rekaman rapat.

**Aksesibilitas:** status ditulis sebagai teks + ikon (check / clock / x), bukan warna saja. QR punya tautan pendek sebagai alternatif.

| ✅ Lakukan | ❌ Jangan |
|---|---|
| Sediakan jalan keluar yang setara: Catatan Manual | Menulis "rapat tidak bisa dimulai karena Anda" |
| Tamu tanpa akun cukup lewat QR/lisan | Meminta tamu membuat akun |
