# Campuran Bahasa Indonesia–Inggris (D-007)

> Status: v0.1, 30 Nov 2026. Rapat kantor Indonesia sering menyisipkan istilah Inggris ("deadline", "follow up", "meeting", "invoice", "approve"), terutama istilah bisnis & logistik (AWB, POD, COD, ETA, SLA, KPI). Dokumen ini mengatur cara engine dan UI menanganinya **tanpa menambah AI** (D-006).

## 1. Temuan

Probe kualitatif pada percakapan nyata Indonesia (detail di `02-hasil-eksperimen.md` bagian D):

1. **Paksa bahasa Indonesia di ASR.** Kata dan kalimat Inggris tetap ditulis dalam bahasa Inggris ("di chat", "lagi order", "Go ahead please"). Bahasa yang dipaksa tidak merusak campuran bahasa.
2. **Deteksi bahasa otomatis tidak bisa dipakai.** Qwen otomatis menganggap Bahasa Indonesia sebagai Melayu dan menulis ejaan Malaysia ("minit"). Whisper otomatis menghasilkan Spanyol/Portugis palsu.
3. **Whisper cenderung meng-Inggris-kan** kata Indonesia ("mesin bor" → "mesin board"). Qwen3-ASR lebih tepat, jadi tetap jadi ASR utama.
4. **Halusinasi** "Jangan lupa like, share, dan subscribe ya." muncul pada 0.8% potongan Whisper dan perlu difilter dengan aturan (kebijakan AI §3.7).
5. Di obrolan telepon santai, kata Inggris jarang (±4% potongan, dan sebagian positif palsu). Frekuensi di **rapat kantor** belum diketahui dan harus diukur di PoC.
6. **Glosarium sebagai hotwords ASR berbahaya.** Uji A/B pada audio identik: dengan hotwords, Whisper menulis "POD Rungkut Surabaya" di dua segmen yang sama sekali tidak membahasnya. Tanpa hotwords, istilah itu tidak muncul. Glosarium hanya dipakai untuk **koreksi pasca-ASR** (aturan).
7. **Bahasa daerah juga muncul.** Di percakapan yang sama, pembicara menyisipkan bahasa Jawa ("kudu", "nekwe"). ASR yang dipaksa Indonesia menuliskannya tidak akurat. Ini perlu masuk cakupan uji PoC (rapat cabang daerah).

## 2. Desain penanganan (logika dulu)

| Lapisan | Penanganan | Kelas |
|---|---|---|
| **ASR** | Bahasa **dipaksa Indonesia** (`language="Indonesian"` Qwen3-ASR / `language="id"` Whisper). Deteksi otomatis dimatikan. Glosarium **tidak** disuntikkan ke ASR secara default (`MM_ASR_GLOSSARY_HINT=0`): uji A/B 30 Nov 2026 menunjukkan Whisper menghalusinasikan istilah glosarium ("POD Rungkut Surabaya") pada audio tidak jelas. | P (lokal) |
| **Koreksi pasca-ASR** | Peta varian salah-dengar → istilah kanonik. Contoh: `dedlain → deadline`, `folo ap → follow up`, `aprove/apruf → approve`, `inpois → invoice`, `pi o di → POD`, `i ti ei → ETA`. Fuzzy fonetik hanya untuk token di luar leksikon ID/EN (kebijakan AI §3.1). | L |
| **Leksikon** | Dua leksikon: kata umum Indonesia + kata umum Inggris. Kata yang ada di salah satunya **tidak** dikoreksi fuzzy, supaya istilah Inggris yang benar tidak diubah jadi kata Indonesia **dan sebaliknya** ("bor" tidak boleh jadi "board"). Kata yang juga kata Indonesia (data, sistem) diperlakukan netral. | L |
| **Filter halusinasi** | Daftar frasa ("jangan lupa like, share…") + ambang sinyal ASR (kebijakan AI §3.7) | L |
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
| Konfigurasi bahasa ASR | Konfirmasi bahasa dipaksa Indonesia pada rapat kantor yang bercampur | English-term error ≤10% tanpa ejaan Melayu |
| Frekuensi campuran bahasa | % segmen rapat kantor yang mengandung istilah Inggris | Baseline untuk prioritas glosarium |
| Recall kandidat tugas dengan kalimat Inggris | Kalimat seperti "Budi, can you follow up by Friday?" | ≥85% |
