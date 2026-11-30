# Campuran Bahasa Indonesia–Inggris (D-007)

> Status: v0.1, 30 Nov 2026. Rapat kantor Indonesia sering menyisipkan istilah Inggris ("deadline", "follow up", "meeting", "invoice", "approve"), terutama istilah bisnis & logistik (AWB, POD, COD, ETA, SLA, KPI). Dokumen ini mengatur cara engine dan UI menanganinya **tanpa menambah AI** (D-006).

## 1. Temuan

{{PROBE}}

## 2. Desain penanganan (logika dulu)

| Lapisan | Penanganan | Kelas |
|---|---|---|
| **ASR** | Konfigurasi bahasa sesuai temuan probe (bagian 1). Glosarium dwibahasa disuntikkan sebagai `context` (Qwen3-ASR) / `hotwords` (Whisper). | P (lokal) |
| **Koreksi pasca-ASR** | Peta varian salah-dengar → istilah kanonik. Contoh: `dedlain → deadline`, `folo ap → follow up`, `aprove/apruf → approve`, `inpois → invoice`, `pi o di → POD`, `i ti ei → ETA`. Fuzzy fonetik hanya untuk token di luar leksikon ID/EN (kebijakan AI §3.1). | L |
| **Leksikon** | Dua leksikon: kata umum Indonesia + kata umum Inggris. Kata yang ada di salah satunya **tidak** dikoreksi fuzzy, supaya istilah Inggris yang benar tidak diubah jadi kata Indonesia. | L |
| **Aturan tugas/keputusan** | Pola dwibahasa sejak awal (`tolong|please`, `saya akan|I'll`, `disepakati|agreed`, `paling lambat|by`). | L |
| **Tanggal** | `dateparser` dengan `languages=["id","en"]` + aturan relatif Indonesia (kebijakan AI §3.5) | L |
| **Angka** | ITN dwibahasa: "dua koma lima persen" / "two point five percent" → 2,5%. Format tampilan mengikuti lokal Indonesia. | L |
| **Pencarian** | Indeks teks ganda: token asli + bentuk kanonik glosarium. Pencarian "follow up" menemukan "folo ap" yang belum dikoreksi. | L |
| **Identifikasi pembicara** | Tidak terpengaruh bahasa. Voiceprint berbasis karakteristik suara (model dilatih multibahasa: VoxCeleb). | P |
| **UI** | Istilah Inggris ditampilkan apa adanya (tanpa miring/penanda khusus). Microcopy UI tetap Bahasa Indonesia. | — |

## 3. Glosarium dwibahasa (dikelola admin)

| Kolom | Contoh |
|---|---|
| `canonical` | `follow up` |
| `variants` | `folo ap`, `follow ap`, `folow up`, `pololap` |
| `lang` | `en` |
| `type` | `term` / `person` / `place` / `customer` / `code` |
| `context_hint` | ya/tidak (ikut disuntikkan ke ASR) |

Sumber awal: istilah logistik internal, nama cabang/hub, nama pelanggan utama, nama karyawan (dari direktori), dan istilah Inggris kantor yang umum. **Varian salah-dengar dikumpulkan dari koreksi manusia** di layar review: setiap kali notulis membetulkan istilah, sistem menawarkan "Tambahkan ke glosarium?". Glosarium membaik tanpa AI.

## 4. Uji di PoC

| Metrik | Cara ukur | Target awal |
|---|---|---|
| WER keseluruhan | Transkrip manual rapat yang memang bercampur bahasa | ≤15% (ruang rapat + speakerphone) |
| **English-term error rate** | % istilah Inggris/glosarium di referensi yang salah di hipotesis | ≤10% setelah koreksi glosarium |
| Konfigurasi bahasa ASR | Bandingkan bahasa dipaksa `id` vs otomatis pada rapat bercampur | Pilih yang English-term error lebih rendah **tanpa** menaikkan WER total |
| Recall kandidat tugas dengan kalimat Inggris | Kalimat seperti "Budi, can you follow up by Friday?" | ≥85% |
