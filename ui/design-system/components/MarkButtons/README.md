# MarkButtons

Tiga tombol besar (Keputusan, Tugas, Penting) untuk menandai momen saat rapat. Ini sinyal terkuat bagi rule engine, sehingga MoM tidak perlu AI (D-006).

**Kapan dipakai:** RoomRecorder (tablet) dan mode Catatan Manual. Di laptop tersedia pintasan `K` / `T` / `P`.

| Prop | Tipe | Keterangan |
|---|---|---|
| `onMark` | `(kind: 'decision'\|'action'\|'important', at: number) => void` | Membuat `Bookmark` di engine |
| `disabled` | boolean | Saat `paused` tetap aktif (tanda tanpa audio) |

**Perilaku:** satu ketuk → flash `brand-tint` selama `dur-base` → toast "Keputusan ditandai · 00:12:41 [Urungkan] [+ Catatan]". Engine mengambil ±30 detik di sekitar tanda sebagai kandidat.

**Ukuran:** tinggi minimum `target-mark` (96px), radius `radius-lg`, ikon 28px, label `recorder-button`.

| ✅ Lakukan | ❌ Jangan |
|---|---|
| Sediakan Urungkan di toast | Konfirmasi dialog setiap ketuk |
| Biarkan notulis menambah catatan singkat | Mewajibkan catatan |
