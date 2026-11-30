# ConsentGate

Dialog persetujuan untuk **satu** tujuan (rekaman standing, sidik suara, AI lokal per rapat, data pelatihan), dengan dua pilihan berbobot setara (UU PDP Ps. 20–22, 24).

| Prop | Tipe | Keterangan |
|---|---|---|
| `purpose` | `recording` · `voiceprint` · `local_ai_summary` · `model_training` | Satu gate = satu tujuan, tidak pernah dibundel |
| `summary` | string | 1–2 kalimat bahasa awam: tujuan, tempat diproses, retensi, hak menolak |
| `details` | `{label, value}[]` | Lapis kedua: tujuan, data, diproses di mana, retensi, akses, hak, kontak DPO |
| `noticeVersion` | string | Dikirim ke engine sebagai bukti (`ConsentRecord`) |
| `onDecision` | `(granted: boolean) => void` | Kedua tombol memanggilnya |

**Aturan:** tombol "Setuju" dan "Tidak setuju" **sama gayanya** (`mm-btn--secondary`). Tidak ada checkbox pra-centang. Esc/tutup = menolak. Retensi ditulis konkret ("30 hari"), bukan "selama diperlukan".

**Token:** ikon perisai `privacy` di atas `privacy-tint`. Dialog `radius-lg`, `shadow-3`.

**Aksesibilitas:** `role="dialog"`, `aria-modal`, fokus awal ke judul, `aria-describedby` ke ringkasan.
