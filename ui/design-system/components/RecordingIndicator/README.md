# RecordingIndicator

Indikator status rekam yang selalu terlihat, supaya peserta tahu kapan suaranya direkam (transparansi, UU PDP Ps. 5 & 16).

**Kapan dipakai:** di semua layar perekam (RoomRecorder) dan di header rapat pada web review selama rekaman berjalan.

| Prop | Tipe | Default | Keterangan |
|---|---|---|---|
| `state` | `armed` · `recording` · `paused` · `processing` · `error` · `manual` | `armed` | `manual` = mode Catatan Manual (tanpa audio) |
| `elapsed` | number (detik) | 0 | Ditampilkan `tabular-nums` |
| `size` | `md` · `lg` | `md` | `lg` untuk tablet ruang rapat |

**Token:** `recording` + `recording-tint` hanya untuk state `recording`. `warning` untuk `paused`. `danger` untuk `error`. Garis putus-putus `border-strong` untuk `manual`.

**Aksesibilitas:** `role="status"` + `aria-live="polite"`. Denyut titik (`dur-pulse`) mati saat `prefers-reduced-motion`, dan teks "Merekam" tetap ada.

| ✅ Lakukan | ❌ Jangan |
|---|---|
| Tampilkan terus selama merekam, tidak bisa disembunyikan | Memakai merah `recording` untuk error atau notifikasi lain |
| Ganti ke `manual` saat ada peserta yang tidak setuju | Menampilkan `recording` sebelum check-in lengkap |
