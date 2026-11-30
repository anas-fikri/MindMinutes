# SpeakerChip

Label nama pembicara yang selalu menunjukkan **sumber** dan **keyakinan**, dengan aksi koreksi cepat.

| Prop | Tipe | Default | Keterangan |
|---|---|---|---|
| `name` | string | "Pembicara n" | — |
| `source` | `voiceprint` · `name_mention` · `manual` · `unknown` (+ `platform` fase online) | `unknown` | Dari `identity_source` engine. **Tidak ada sumber AI** (D-006). |
| `confidence` | `high` · `medium` | `high` | `medium` → titik `warning` + "perlu cek". Keyakinan rendah = engine mengirim `unknown`. |
| `colorIndex` | 0–11 | auto | Hanya untuk identitas pasti (`spk-0`…`spk-11`, inisial `on-speaker`) |

| Sumber | Gaya | Ikon |
|---|---|---|
| voiceprint | Solid warna pembicara | audio-waveform |
| manual | Solid warna pembicara | user-check |
| name_mention | Putus-putus `border-strong`, miring, "Saran:" | at-sign |
| unknown | Putus-putus `unknown` | circle-help |

**Menu:** Beri/ganti nama (berlaku untuk **semua** ucapan cluster) · Gabungkan dengan… · Ini bukan saya · Ini saya. Rename memakai undo 10 detik.

**Aksesibilitas:** `aria-haspopup="menu"`. Label terbaca: "Saran: Andi P., disebut namanya sebelum giliran ini, perlu konfirmasi".
