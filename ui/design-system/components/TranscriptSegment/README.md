# TranscriptSegment

Satu blok ucapan pembicara di transkrip: chip pembicara, timestamp yang bisa diputar, teks dengan penanda kata ragu, koreksi glosarium, dan overlap.

| Prop | Tipe | Keterangan |
|---|---|---|
| `speaker` | SpeakerChip props | Nama per **blok**, bukan per kalimat (77% ucapan <2 detik) |
| `start` | number | Klik timestamp = putar audio dari titik itu |
| `words` | `{w, conf, corrected_from?}[]` | `conf` rendah → garis bawah titik `warning`. `corrected_from` → garis bawah halus + tooltip teks asli |
| `overlap` | boolean | Tag "Bicara bersamaan" |
| `needsReview` | boolean | Latar `warning-tint` + garis kiri `warning` |
| `bookmark` | `decision` · `action` · `important` | Tag "Ditandai: …" |

**Campuran bahasa (D-007):** istilah Inggris ("deadline", "follow up", "POD") ditampilkan apa adanya, tanpa miring. Glosarium hanya menyeragamkan ejaan dan setiap koreksi bisa dilihat asalnya.

**Aksesibilitas:** setiap blok berupa `<article>`. Nama & timestamp dibacakan sebelum teks. Edit inline: Enter simpan, Esc batal.
