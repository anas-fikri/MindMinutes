# ReviewQueue

Antrean hal yang perlu dicek sebelum terbit, diurutkan berdasar dampak. Notulis tidak perlu membaca ulang seluruh transkrip.

**Urutan:** (1) tugas tanpa PIC pasti → (2) kandidat keputusan dari aturan → (3) pembicara tidak dikenal → (4) saran nama dari sebutan → (5) angka/istilah ragu.

| Prop | Tipe | Keterangan |
|---|---|---|
| `items` | `{kind, count, summary, target}[]` | Dari event engine `review.required` |
| `onResolve` | `(id) => void` | — |

**Keyboard-first:** `J`/`K` pindah, `Enter` konfirmasi, `E` edit, `Space` putar audio 5 detik di sekitar item. Progres ditampilkan sebagai teks + bar (`role="progressbar"`).

**Catatan data:** di ruangan buruk, 24–44% cluster bisa tetap "tidak dikenal" (hasil eksperimen engine). Rename sekali per cluster harus secepat mungkin.
