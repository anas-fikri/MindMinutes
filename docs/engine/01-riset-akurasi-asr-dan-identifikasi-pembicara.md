# MindMinutes — Riset Akurasi Transkripsi & Identifikasi Pembicara

> Status: riset awal (desk research + verifikasi paper primer), 30 Nov 2026
> Eksperimen langsung di CPU sudah dijalankan pada data Indonesia publik (bukan rekaman rapat sendiri). Hasilnya di `02-hasil-eksperimen.md`. Target biaya: **nol biaya berulang, hanya server** (lihat 7.1). Semua angka berasal dari benchmark publik atau klaim vendor. Labelnya: **[Fakta-benchmark]** (sudah dicek ke paper/repo primer), **[Klaim vendor]**, **[Estimasi]**, **[Hipotesis]**.
> **Update keputusan (30 Nov 2026):** D-003 rekam berbasis persetujuan, D-005 ruang rapat dulu, D-006 minimalisasi AI (LLM tidak dipakai untuk penamaan/ringkasan default), D-007 campuran bahasa. Bagian yang terdampak diberi catatan. Lihat `docs/architecture/keputusan.md`.

---

## 1. Kesimpulan

| Kemampuan | Seberapa bisa? | Siap produksi? |
|---|---|---|
| **Transkripsi Bahasa Indonesia (ASR)** | Audio bersih (kalimat dibacakan): WER **2–8%**. Rapat nyata: error naik **~2x atau lebih**. Pada rapat DPR/KPK/KY, whisper-small zero-shot mencatat 38.9% WER vs 23.0% di audio bacaan, dan setelah fine-tune turun ke 16.0% **[Fakta-benchmark]**. Realistis untuk produk: **10–25% WER [Estimasi]**. | **Ya**, untuk MoM (ringkasan, keputusan, action item). **Tidak** untuk notulen verbatim/legal tanpa review manusia. |
| **Memisahkan pembicara (diarization)** | Benchmark rapat, mic dekat atau relatif bersih: DER **~11–20%**. Rapat *far-field* satu perangkat (NOTSOFAR): DER **18–44%** tergantung sistem **[Fakta-benchmark]**. | **Ya**, dengan UI koreksi. Kualitas sangat bergantung pada mic. |
| **Memberi nama pembicara (identification)** | **Bagian tersulit.** Pada rapat far-field satu mic (Inggris), error "kata + nama pembicara benar lintas rapat" (SI-cpWER) untuk cascade komersial terbaik masih **36–61%**. Ada sistem yang "menemukan" 71–75 identitas padahal orangnya cuma 12 **[Fakta-benchmark]**. | **Bersyarat**: jangan andalkan voiceprint saja. |

**Rekomendasi inti:** nama pembicara jangan ditentukan dari voiceprint saja. Pakai **hierarki sumber identitas**:

1. **Metadata platform online.** Bot Zoom/Teams native bisa ambil audio per peserta beserta namanya, jadi atribusi mendekati 100% [Klaim vendor].
2. **Satu mic/channel per orang**, atau mic array, kalau memungkinkan.
3. **Voiceprint enrollment yang disengaja** (closed-set: hanya peserta yang diundang), dicocokkan per **cluster** dengan threshold. Di bawah threshold, label **"Tidak dikenal"**.
4. **Saran nama dari sebutan** (aturan deterministik: "Pak Budi, silakan" sebelum giliran berikutnya). Ini menggantikan inferensi LLM sesuai D-006. Riset juga menunjukkan LLM yang dibiarkan menimpa label justru **menambah** salah atribusi.
5. **Human-in-the-loop**: rename satu cluster, semua segmennya ikut terganti.

**Tuas akurasi terbesar adalah hardware/kanal audio, bukan pilihan model.** Di challenge NOTSOFAR-1, sistem multi-channel terbaik error-nya **51% lebih rendah** daripada single-channel terbaik (tcpWER 10.8% vs 22.2%).

**Risiko non-teknis terbesar:** voiceprint adalah **data biometrik**, jadi termasuk **data pribadi spesifik** menurut UU PDP No. 27/2022. Butuh persetujuan eksplisit, DPIA, enkripsi, dan retensi terbatas. Microsoft sudah mempensiunkan Azure Speaker Recognition (30 Sep 2025), dan AWS/Microsoft dilaporkan keluar dari voice biometrics karena risiko deepfake.

---

## 2. Tiga masalah berbeda yang sering dicampur

| Istilah | Pertanyaan yang dijawab | Output | Metrik |
|---|---|---|---|
| ASR (speech-to-text) | *Apa* yang diucapkan? | Teks + timestamp kata | WER / CER |
| Diarization | *Kapan* orang yang *sama* bicara? | "Speaker_0, Speaker_1…" (anonim, per rekaman) | DER (missed + false alarm + confusion) |
| Speaker identification | *Siapa* nama orang itu, konsisten lintas rapat? | "Budi", "Sari", "Tidak dikenal" | Akurasi atribusi nama, SI-cpWER, EER |

Error menumpuk ke hilir: ASR salah → kata salah. Diarization salah → kalimat tertempel ke orang lain. Identifikasi salah → **action item jatuh ke PIC yang salah**. Kegagalan terakhir inilah yang paling merusak kepercayaan user.

---

## 3. Akurasi ASR Bahasa Indonesia

### 3.1 Benchmark audio bersih/bacaan

| Model | WER Indonesia | Dataset | Sumber |
|---|---|---|---|
| Qwen3.5-Omni-Plus | 2.06% | FLEURS-102 | Paper FireRedAudio (2026) |
| ElevenLabs Scribe v1 | 2.4% / 3.1% | FLEURS | Halaman vendor, tidak konsisten antar-halaman **[Klaim vendor]** |
| FireRedAudio | 2.49% | FLEURS-102 | Paper FireRedAudio |
| Gemini 3.1 Pro | 3.17% | FLEURS-102 | Paper FireRedAudio |
| Gemini Flash 2 | 3.7% | FLEURS | Halaman ElevenLabs **[Klaim vendor]** |
| **Whisper large-v3** (open-source) | **6.5%** FLEURS, **7.8%** Common Voice 17, **8.0%** Dataocean | — | Paper Dolphin, Tabel 6–8 **[Fakta-benchmark]**. Halaman ElevenLabs menyebut 7.7% FLEURS. |
| Whisper medium / small | 11.5% / 18.1% | FLEURS | Paper Dolphin |
| Deepgram Nova-2 | 10.4% | FLEURS | Halaman ElevenLabs **[Klaim vendor]** |

**Artinya:** model komersial/LLM-audio terbaru unggul sekitar 2–3x dibanding Whisper large-v3 di audio bersih. Ukuran model juga penting: small → large-v3 menurunkan error ~3x.

### 3.2 Gap ke kondisi rapat (sudah diverifikasi)

**Studi ASR Indonesia dengan variasi gaya bicara** (Adila dkk., O-COCOSDA 2024, Tabel 3). Dataset IDSV ~80 jam, termasuk **rekaman rapat DPR, KPK, KY**.

| Kelompok uji | Contoh data | SNR | whisper-small zero-shot | mms-1b-all | **whisper-small fine-tuned** |
|---|---|---|---|---|---|
| RFM: bacaan, formal | Common Voice, FLEURS | 17–19 dB | 23.04% | 15.53% | 13.12% |
| **SFM: spontan, formal** | **Rapat DPR/KPK/KY** | 12–16 dB | **38.85%** | 37.93% | **15.98%** |
| SIM: spontan, informal | Talkshow, podcast | 19–21 dB | 22.85% | 35.89% | 13.04% |
| **SIC: spontan + overlap** | Podcast dengan suara bertumpuk | 30–43 dB | 40.66% | 54.29% | **29.64%** (terburuk) |

Temuan paper:

- **Gaya bicara (spontan vs bacaan) paling berpengaruh.** Rekaman rapat parlemen membuat WER zero-shot naik ~1.7x dibanding audio bacaan.
- **Fine-tuning dengan data domain** memangkas error rapat dari 38.9% ke 16.0%, sebuah lompatan besar. Data internal yang dilabeli adalah aset.
- **Overlap (bicara bertumpuk) adalah pembunuh akurasi.** Model terbaik pun masih ~30% di sana.
- Sisa error yang dominan: **nama orang, homofon, istilah, dan code-switching bahasa Inggris**. Persis risiko untuk MoM.

**Challenge NOTSOFAR-1** (CHiME-8, 315 rapat Inggris nyata di 30 ruangan, 4–8 peserta, eval set, Tabel 2–3):

| Track | Juara (USTC) tcpWER | Baseline tcpWER |
|---|---|---|
| Single-channel (1 perangkat) | 22.2% | 41.4% |
| Multi-channel (mic array 7 kapsul) | **10.8%** | 28.3% |

Itu sistem riset terbaik dunia, dalam bahasa Inggris. Mic array memberi perbaikan **51% relatif**.

**Faktor lain:** overlap di korpus AMI ~19% dari waktu bicara (16–25% tergantung definisi). Code-switching Indo-Inggris dan istilah logistik (AWB, resi, manifest, linehaul, POD, COD, nama cabang/pelanggan) belum punya benchmark publik.

### 3.3 [Estimasi] WER realistis untuk rapat Bahasa Indonesia

Diturunkan dari faktor degradasi bacaan → rapat (~1.7–2x) di atas, ditambah penalti far-field dari NOTSOFAR.

| Skenario | Model komersial terbaik | Whisper large-v3 (tanpa fine-tune) |
|---|---|---|
| Online meeting (headset/laptop per orang) | 6–12% | 10–18% |
| Ruang rapat + speakerphone / mic array | 10–18% | 15–25% |
| HP di tengah meja, ruangan bergema | 15–30% | 25–40% |

**Wajib divalidasi lewat PoC** (bagian 8).

**Kabar baiknya:** MoM itu ringkasan, bukan verbatim. LLM summarizer cukup toleran terhadap WER 10–20% **[Hipotesis]**. Yang tetap kritis adalah **nama orang, angka, tanggal, dan nomor dokumen**. Mitigasinya: glosarium sebagai `context`/hotwords ASR dan koreksi **deterministik** berbasis glosarium (D-006, tanpa LLM).

---

## 4. Akurasi diarization (siapa = orang yang sama?)

### 4.1 Benchmark umum

Tabel resmi repo pyannote (update 2025-09), **tanpa collar**, overlap ikut dihitung. Status: **[Klaim vendor]**.

| Dataset | Kondisi | pyannote 3.1 | community-1 (open) | precision-2 (komersial) |
|---|---|---|---|---|
| AMI IHM | Rapat, headset per orang | 18.8 | 17.0 | 12.9 |
| **AMI SDM** | **Rapat, 1 mic jauh** | 22.7 | 19.9 | 15.6 |
| AliMeeting ch1 | Rapat Mandarin, mic jauh | 24.5 | 20.3 | 15.2 |
| AISHELL-4 | Rapat Mandarin | 12.2 | 11.7 | 11.4 |
| DIHARD 3 | Campuran domain sulit | 21.4 | 20.2 | 14.7 |
| VoxConverse | Debat/berita | 11.2 | 11.2 | 8.5 |

Pembanding lain:

- **Benchmark independen ETH Zurich** (196.6 jam, 5 bahasa, collar 0.25 s) **[Fakta-benchmark]**: pyannoteAI terbaik, rata-rata **11.2%**. **DiariZen** jadi alternatif open-source terkuat (**13.3%**; VoxConverse 5.2%). Sortformer v2-streaming 7.0% di AliMeeting. Error terbesar adalah **missed speech**, lalu **speaker confusion** yang naik saat pembicara banyak.
- **NVIDIA Nemotron 3 Diarization** (open-weight, streaming, maks. **8 speaker**): AMI SDM 11.14, CALLHOME 9.10 (referensi forced-alignment, jadi tidak bisa dibandingkan langsung).

### 4.2 Benchmark rapat far-field satu perangkat (NOTSOFAR, 129 rapat)

Dari paper *"Who Said What, and Will It Be Remembered?"* (2026), Tabel 5, kondisi Clean / Noisy **[Fakta-benchmark]**:

| Komponen diarization | DER Clean | DER Noisy |
|---|---|---|
| DiariZen md-v2 (open) | **18.3%** | 29.5% |
| pyannoteAI Precision-2 | 25.4% | 33.0% |
| pyannote Community-1 (open) | 30.4% | 37.5% |
| AssemblyAI Universal-3 Pro | 42.6% | 48.2% |
| Deepgram Nova-3 | 42.0% | 59.8% |
| GPT-4o Transcribe Diarize | 43.1% | 46.9% |
| ElevenLabs Scribe v2 | 44.1% | 48.1% |

**Bacaan praktis:**

- Diarization relatif **language-agnostic** (berbasis karakteristik suara), jadi angka ini lebih bisa ditransfer ke Bahasa Indonesia dibanding angka ASR **[Hipotesis yang wajar]**.
- Diarization bawaan API transkripsi komersial **jauh lebih lemah** daripada model diarization khusus (DiariZen/pyannote). Ini alasan kuat untuk menjalankan diarization **sendiri** walaupun ASR-nya pakai API.
- Error terkonsentrasi di interupsi pendek ("iya", "betul"), overlap, peserta yang jarang bicara, dan suara mirip.

---

## 5. Akurasi identifikasi nama (voiceprint)

### 5.1 Data verifikasi speaker (ECAPA-TDNN, model embedding standar)

| Kondisi uji | EER | Sumber |
|---|---|---|
| VoxCeleb1-O, ucapan utuh (~8 s) | ~0.87% | Paper ECAPA2 |
| Ucapan dipotong ≤4 s | ~1.23% | Paper MFA-TDNN |
| Set ucapan pendek (Vox1-S) | ~11.05% | Paper ECAPA2 |
| Trial 1 detik | 18.4% (10.3% setelah training khusus segmen pendek) | Paper "Beyond Short Segments" |
| Sub-detik, audio telepon | ~30% (semua arsitektur) | Benchmark sub-second embedder (2026) |

**Artinya:** voiceprint **sangat akurat untuk audio ≥4 detik yang bersih**, tapi **runtuh untuk potongan pendek**. Rapat penuh dengan potongan pendek.

### 5.2 Bukti end-to-end: identitas persisten lintas rapat

Paper *"Who Said What, and Will It Be Remembered?"* (2026) menguji 5 cascade komersial (ElevenLabs, pyannoteAI, AssemblyAI, Deepgram, OpenAI), semuanya memakai voiceprint pyannoteAI (threshold 50, enrollment ≤30 s), pada 129 rapat NOTSOFAR, satu kanal, bahasa Inggris **[Fakta-benchmark]**:

| Sistem | cpWER Clean (per rapat) | **SI-cpWER Clean** (nama konsisten lintas rapat) | SI-cpWER Noisy | Identitas ditemukan (asli: 12) |
|---|---|---|---|---|
| ElevenLabs Scribe v2 | 33.6% | **36.1%** | 53.9% | 14–16 |
| pyannoteAI | 39.5% | 44.8% | 69.4% | **75** |
| AssemblyAI Universal-3 Pro | 37.2% | 48.3% | 58.3% | 14 |
| Deepgram Nova-3 | 55.1% | 58.7% | 79.2% | 26 |
| OpenAI gpt-4o-transcribe-diarize | 47.2% | 61.1% | 76.0% | **71** |
| WhisperX (open: Whisper + pyannote) | 50.0% | 50.4% | 65.3% | 20 |
| SE-DiCoW (open, akademik) | 25.6% | 32.2% | 49.5% | 24 |
| ThyVoice (sistem penulis paper) | 35.5% | 34.9% | 51.3% | 14 |

Cara membacanya:

- **cpWER/SI-cpWER** menghitung kata yang salah **atau** tertempel ke orang yang salah. Karena itu angkanya jauh lebih tinggi daripada WER biasa.
- **Fragmentasi identitas** adalah risiko nyata: satu orang bisa "terpecah" jadi banyak profil. Di MindMinutes, efeknya: riwayat action item satu orang tersebar ke banyak "orang".
- Setting di paper ini **open-roster** (sistem harus menemukan sendiri siapa saja, tanpa daftar peserta), jadi lebih sulit daripada desain **closed-roster** (enroll karyawan + daftar undangan rapat) yang direkomendasikan untuk MindMinutes.
- **Caveat:** penulis mengusulkan sistemnya sendiri (ThyVoice), datanya bahasa Inggris, dan protokolnya ketat. Angka absolutnya sebaiknya dipakai sebagai **batas bawah realistis untuk single-device far-field**, bukan target.

Pelajaran desain dari paper itu:

- **Jangan enroll dari audio yang overlap.** Buang interval di mana orang lain juga bicara sebelum membuat atau memperbarui voiceprint.
- **Gate pembaruan voiceprint.** Hanya update dari bukti bersih dan confidence tinggi. Voiceprint yang "tercemar" merusak semua rapat berikutnya.
- Kualitas diarization lokal membatasi semua tahap setelahnya.

### 5.3 Peran LLM untuk menebak nama

Paper *"From Who Said What to Who They Are"* (2025) **[Fakta-benchmark]**:

- Pipeline SD + ASR + LLM menurunkan DER **29.7% relatif** pada percakapan klinisi–pasien (peran jelas berbeda).
- Pada rapat AMI (peran homogen, misalnya semua "developer"), perbaikannya lebih kecil. LLM kecil (Qwen-3-8B) **gagal** memperbaiki.
- Kalau LLM diizinkan **menimpa** label (GPT-full), **confusion justru naik**. Yang berhasil: LLM dipakai hanya bila sangat yakin, digabung majority vote dengan label akustik, plus untuk **menggabungkan cluster yang terpecah**.

Implikasinya untuk MindMinutes: konteks percakapan berguna sebagai *bukti lemah*, bukan pengambil keputusan final. **Sesuai D-006, LLM tidak dipakai untuk penamaan.** Konteks dimanfaatkan lewat aturan sebutan nama (`docs/architecture/01-kebijakan-minimalisasi-ai.md` §3.4). Budaya rapat Indonesia yang sering menyapa dengan nama ("Pak Andi, silakan") kemungkinan membantu **[Hipotesis, perlu diuji]**.

### 5.4 Rujukan produk

| Produk | Pendekatan | Catatan |
|---|---|---|
| Microsoft Teams Rooms | Voice profile enrollment + Intelligent Speaker bersertifikat | Yang belum enroll tampil sebagai "Speaker". Kualitas turun di hardware non-sertifikasi. Voice profile dihapus setelah 1 tahun tidak dipakai. |
| pyannoteAI precision-2 | Voiceprint dari ≤30 s audio bersih, `threshold`, mode `exclusive`, confidence 0–100 | Bisa salah match ke orang yang tidak hadir, jadi threshold wajib. Voiceprint harus disimpan sendiri. |
| Recall.ai (meeting bot) | Audio terpisah per peserta (Zoom/Teams native bot) | Diklaim atribusi "100%" [Klaim vendor]. Tidak berlaku kalau beberapa orang berbagi satu laptop/mic. |
| Azure Speaker Recognition | — | **Dipensiunkan 30 Sep 2025**, tanpa pengganti langsung |

### 5.5 [Estimasi] akurasi nama per skenario (closed-roster, sudah enroll)

| Skenario | Akurasi nama (% durasi bicara) | Catatan |
|---|---|---|
| Online meeting, 1 orang = 1 akun, via metadata platform | ~98–100% | Gagal kalau satu laptop dipakai beberapa orang |
| Ruang kecil (≤6 orang), mic array/speakerphone bagus, semua enroll | ~80–90% otomatis, **≥95% setelah koreksi** | Sisa error: interupsi pendek & overlap |
| Ruang rapat, satu perangkat biasa / HP di meja | ~60–80% otomatis | Mendekati kondisi NOTSOFAR. Review manusia wajib. |
| Tanpa enrollment | Hanya label anonim + saran dari sebutan nama (aturan) | — |

---

## 6. Aspek hukum & keamanan (UU PDP No. 27/2022)

> Ini bukan nasihat hukum. Wajib divalidasi tim legal/DPO.

| Isu | Implikasi untuk MindMinutes |
|---|---|
| Voiceprint untuk identifikasi = **data biometrik = data pribadi spesifik** (Pasal 4) | Persetujuan **eksplisit** dan terdokumentasi per orang, bisa dicabut kapan saja (hapus voiceprint) |
| Pemrosesan data spesifik = risiko tinggi | Lakukan **DPIA** sebelum go-live |
| Pakai API ASR luar negeri | Audio rapat keluar wilayah. Cek ketentuan transfer lintas negara, DPA dengan vendor, opsi zero-retention. |
| Rekaman rapat itu sendiri | Notifikasi + persetujuan peserta (termasuk tamu eksternal), indikator "sedang merekam", kebijakan retensi audio |
| Risiko deepfake/voice cloning | Voiceprint dan audio mentah adalah aset sensitif: enkripsi at-rest, RBAC ketat, audit log, retensi terbatas (misalnya hapus voiceprint yang tidak dipakai 12 bulan) |
| Regulasi turunan | PP turunan dan lembaga PDP masih berproses (per sumber 2026). Pantau terus. |

**Opsi desain privacy-first:** jalankan pembuatan voiceprint dan matching **on-prem**, sehingga biometrik tidak pernah keluar. Hanya audio/teks yang (opsional) dikirim ke API ASR.

---

## 7. Arsitektur yang direkomendasikan

```
[Consent check-in]──►[Capture + Tandai]──►[VAD]──►[Diarization (self-host)]──►[Speaker naming per cluster]──►[ASR per segmen]
                                                                                    ▲                              │
                                                     voiceprint (on-prem, consent) ─┤                              ▼
                                                     sebutan nama (aturan) ─────────┘   [Rule engine: glosarium, tanggal, kandidat
                                                                                         keputusan/tugas, template MoM]──►[Review UI]──►[Publish]
                                                                                         (LLM lokal opsional, default OFF)
```

**Logika speaker naming (urutan prioritas):**

1. (Fase rapat online) Ada stream/metadata per peserta dari platform? Pakai itu.
2. Ruang rapat: cocokkan embedding cluster (hanya dari segmen tanpa overlap) ke voiceprint peserta yang **diundang**. Skor ≥ threshold berarti nama + confidence.
3. Skor di bawah threshold atau margin: **saran dari sebutan nama** (aturan, ≥2 kejadian konsisten). Tampilkan sebagai *saran*. Tidak ada LLM (D-006).
4. Kalau masih tidak ada: **"Tidak dikenal #n"**. User rename sekali, semua segmen cluster ikut berubah. Voiceprint boleh diperbarui **hanya** dari segmen bersih (gated update) dan dengan consent.

**Prinsip:** lebih baik "Tidak dikenal" daripada **nama yang salah**. Metrik produk yang paling penting adalah **false-name rate**, ditambah **jumlah identitas ganda** (fragmentasi).

### 7.1 Opsi build vs buy

> **Keputusan 30 Nov 2026:** target **nol biaya berulang, hanya biaya server**. Opsi **B (self-host penuh, open-source)** menjadi jalur utama. Opsi A/C hanya sebagai pembanding akurasi saat PoC (opsional, berbayar).

| Opsi | Komponen | Kelebihan | Kekurangan |
|---|---|---|---|
| A. Cloud API penuh | ElevenLabs / AssemblyAI / Deepgram / Google (ASR + diarization bawaan) + LLM | Time-to-market tercepat, ASR Indonesia terbaik | **Biaya per menit**, data keluar negeri, lock-in, diarization bawaan lemah di far-field (DER 42–60% di NOTSOFAR) |
| **B. Self-host penuh (DIPILIH)** | Whisper large-v3/turbo atau Qwen3-ASR-1.7B + pyannote community-1 / Nemotron 3 Diarization + embedding WeSpeaker + **rule engine** (LLM Qwen3 lokal opsional, default OFF) | Data tetap on-prem, **tanpa biaya per menit**, patuh PDP lebih mudah | WER lebih tinggi tanpa fine-tune, butuh MLOps |
| C. Hybrid | ASR via API; diarization + voiceprint self-host | Akurasi ASR tinggi | Masih ada biaya per menit |

**Lisensi model open-source (dicek di HuggingFace, 30 Nov 2026):**

| Model | Lisensi | Boleh komersial/internal bisnis? |
|---|---|---|
| Whisper large-v3 / large-v3-turbo | Apache-2.0 / MIT | Ya |
| Qwen3-ASR-1.7B (dukung Bahasa Indonesia) | Apache-2.0 | Ya |
| pyannote community-1 | CC BY 4.0 (gated, gratis) | Ya, dengan atribusi |
| NVIDIA Nemotron 3 Diarization | OpenMDW-1.1 | Ya (model card: "ready for commercial use"). Maks. 8 pembicara, GPU NVIDIA. |
| Sortformer streaming 4spk v2 | CC BY 4.0 | Ya |
| **DiariZen** (diarization open terbaik di benchmark) | **CC BY-NC 4.0** | **Tidak**: non-komersial. Hindari di produksi. |
| WeSpeaker ResNet34-LM | CC BY 4.0 | Ya, dengan atribusi |
| Qwen3-8B / 14B (LLM untuk MoM) | Apache-2.0 | Ya |

Klaim Qwen3-ASR di model card resminya: rata-rata WER FLEURS 20 bahasa (termasuk id) **6.62** vs Whisper large-v3 **6.85**. Pada News-Multilingual (termasuk id) **12.80** vs **14.80**. Tidak ada angka per-bahasa Indonesia.

Jalur jangka menengah: kumpulkan transkrip yang sudah dikoreksi manusia (dengan consent) sebagai data **fine-tune** ASR. Studi IDSV menunjukkan fine-tune memangkas WER rapat formal dari 38.9% ke 16.0% untuk model kecil.

### 7.2 [Estimasi] gambaran biaya

Asumsi: 50 rapat/minggu × 1 jam ≈ **217 jam audio/bulan**. Kurs ~Rp16.500/USD.

| Komponen | Tarif (agregator, Nov 2026, cek ulang ke vendor) | Per bulan |
|---|---|---|
| ASR cloud batch | ~$0.15–0.40/jam (Chirp ~$0.96/jam) | ~$33–87 (≈ Rp0,5–1,4 juta) |
| Add-on diarization (contoh AssemblyAI) | ~$0.12/jam | ~$26 |
| LLM untuk MoM | Kecil dibanding ASR | — |

**Catatan TCO:** di volume ini cloud ASR murah. Tapi sesuai keputusan "tanpa biaya berulang", yang dipilih adalah self-host, dan biayanya hanya server (capex + listrik). Hasil uji CPU di `docs/engine/02-hasil-eksperimen.md` menunjukkan **Whisper large-v3-turbo int8 berjalan RTF ~0.32 di 4 core CPU**, jadi 217 jam audio per bulan masih masuk akal di server CPU untuk mode batch. GPU hanya diperlukan bila opsi LLM lokal diaktifkan (default OFF, D-006) atau untuk Nemotron Diarization.

---

## 8. Rencana PoC untuk membuktikan akurasi (2–3 minggu)

Belum ada benchmark publik untuk **rapat Bahasa Indonesia**, jadi keputusan engine harus diambil dari data sendiri.

**Dataset (dengan consent tertulis):**

- 15–20 rapat nyata, campuran: online (Zoom/Teams/Meet), ruang rapat + speakerphone, HP di meja.
- 3–10 peserta per rapat, termasuk rapat operasional yang padat istilah logistik.
- Ground truth: transkrip manual + label pembicara untuk **3–5 jam** sampel.
- Enrollment voiceprint ~30 detik per peserta. Uji juga rapat **berurutan** dengan peserta berulang untuk mengukur fragmentasi identitas.

**Engine yang dibandingkan:**

- ASR self-host (utama): faster-whisper large-v3 / turbo, Qwen3-ASR-1.7B.
- Diarization self-host: pyannote community-1, Nemotron 3 Diarization. DiariZen hanya sebagai pembanding riset karena lisensinya non-komersial.
- *Opsional, hanya pembanding akurasi (berbayar):* satu API cloud (mis. ElevenLabs Scribe v2) untuk mengukur gap kualitas.

**Metrik & alat:**

| Metrik | Alat | Usulan target (acceptance criteria) |
|---|---|---|
| WER/CER (normalisasi teks Indonesia: angka, singkatan) | `jiwer` | ≤15% untuk ruang rapat + speakerphone |
| Akurasi entitas (nama, angka, tanggal, no. dokumen) | Skrip custom | ≥95% |
| DER (collar 0, overlap dihitung) | `pyannote.metrics` | ≤20% far-field, ≤12% online |
| cpWER / tcpWER / SI-cpWER | `meeteval` | Pembanding antar-engine |
| Akurasi nama (% durasi bicara dengan nama benar) | Skrip custom | ≥90% peserta ter-enroll (mic bagus) |
| **False-name rate** (nama salah, bukan "Tidak dikenal") | Skrip custom | **≤3%** |
| Fragmentasi (identitas terdeteksi ÷ orang asli) | Skrip custom | ≤1.2 |
| Recall action item vs notulen manusia | Review manual | ≥90% setelah review |
| Latensi & biaya per jam audio | Log | Sesuai budget |

**Output PoC:** tabel perbandingan, rekomendasi engine per skenario, keputusan go/no-go fitur voiceprint, dan rekomendasi hardware ruang rapat.

---

## 9. Keputusan produk yang lebih berpengaruh daripada pilihan model

1. **Hardware rekam.** Mic array/speakerphone di ruang rapat adalah tuas terbesar (NOTSOFAR: 51% lebih baik).
2. **Integrasi online meeting.** Ambil audio per peserta beserta namanya. Untuk rapat online, masalah identifikasi praktis selesai di sini.
3. **UX enrollment + consent** dalam satu alur (rekam 30 detik, setujui, bisa hapus kapan saja).
4. **Closed-roster:** cocokkan hanya ke peserta yang diundang di kalendar, bukan ke seluruh karyawan.
5. **Threshold + "Tidak dikenal"**, jangan pernah memaksakan nama. Update voiceprint secara gated.
6. **Review UI:** rename cluster satu klik, merge identitas ganda, PIC action item wajib dikonfirmasi sebelum publish.
7. **Glosarium perusahaan dwibahasa** untuk keyterm prompting ASR dan koreksi deterministik (D-006, D-007).
8. **Diferensiasi vs Teams/Copilot.** Kalau organisasi sudah punya M365 + Teams Rooms, atribusi suara sudah tersedia di sana. MindMinutes harus unggul di kualitas Bahasa Indonesia, istilah logistik, opsi on-prem, biaya, dan integrasi ke sistem internal.

---

## 10. Gap & langkah berikut

- [x] Eksperimen awal di CPU: WER Whisper/Qwen3-ASR, identifikasi voiceprint, statistik percakapan nyata. Lihat `02-hasil-eksperimen.md`.
- [ ] PoC dengan rapat nyata (bagian 8).
- [ ] Review legal UU PDP + DPA vendor.
- [ ] Putuskan skenario prioritas: online-first atau ruang-rapat-first. Ini menentukan arsitektur identifikasi.

## 11. Log verifikasi (koreksi terhadap ringkasan pencarian awal)

| Klaim awal (dari ringkasan mesin pencari) | Setelah cek paper primer |
|---|---|
| "Whisper large-v2 fine-tuned 13.77% WER" (Adila dkk.) | **Salah.** Yang di-fine-tune whisper-small. WER keseluruhan 14.85%; rapat DPR/KPK/KY 15.98%. |
| NOTSOFAR tcpWER 14.3% MC vs 23.0% SC (dev set satu tim) | Eval set resmi: juara **10.8% MC vs 22.2% SC**; baseline 28.3% / 41.4% |
| Whisper large-v3 FLEURS Indonesia 7.7% | Paper Dolphin: **6.5%** (ElevenLabs menyebut 7.7%) |
| EER ~30% "sub-detik far-field" | Konteksnya **audio telepon** sub-detik (populasi berbahasa Hindi), bukan far-field |

---

## Sumber

**ASR Indonesia**
- Dolphin: A Large-Scale ASR Model for Eastern Languages — https://arxiv.org/abs/2503.20212
- Adila dkk., Enhancing Indonesian ASR: Evaluating Multilingual Models with Diverse Speech Variabilities (O-COCOSDA 2024) — https://arxiv.org/abs/2410.08828
- FireRedAudio (tabel FLEURS-102) — https://arxiv.org/abs/2608.24168
- ElevenLabs Indonesian STT (klaim vendor) — https://elevenlabs.io/speech-to-text/indonesian
- Fine-tune Whisper Indonesia (komunitas) — https://huggingface.co/cahya/whisper-large-id
- Summary of the NOTSOFAR-1 Challenge — https://arxiv.org/abs/2501.17304

**Diarization**
- pyannote-audio benchmark — https://github.com/pyannote/pyannote-audio
- pyannote community-1 model card — https://huggingface.co/pyannote/speaker-diarization-community-1
- Benchmarking Diarization Models (ETH Zurich) — https://arxiv.org/abs/2509.26177
- Nemotron 3 Diarization — https://arxiv.org/abs/2611.12246 , https://www.unite.ai/nvidia-releases-nemotron-3-diarization-open-weight-speaker-model/
- Overlap AMI: Bredin & Laurent — https://arxiv.org/abs/1910.11646 ; joint speech/overlap benchmark — https://arxiv.org/abs/2307.13012

**Speaker identification**
- Who Said What, and Will It Be Remembered? Evaluating Persistent Speaker Attribution Across Meetings — https://arxiv.org/abs/2609.39344
- From Who Said What to Who They Are (LLM identity refinement) — https://arxiv.org/abs/2509.15082
- ECAPA2 — https://arxiv.org/abs/2401.08342
- MFA-TDNN (short utterances) — https://arxiv.org/abs/2202.01624
- Beyond Short Segments — https://arxiv.org/abs/2609.25007
- Benchmarking Speaker Embedders in the Sub-Second Regime — https://arxiv.org/abs/2611.09516
- pyannoteAI identification with voiceprints — https://docs.pyannote.ai/tutorials/identification-with-voiceprints
- Microsoft Teams Rooms voice recognition — https://learn.microsoft.com/microsoftteams/rooms/voice-recognition
- Recall.ai perfect diarization — https://docs.recall.ai/docs/perfect-diarization
- Azure Speaker Recognition retirement — https://mc.merill.net/message/AZ-azure-ai-speaker-recognition-retirement
- AWS & Microsoft exit voice biometrics — https://idtechwire.com/aws-and-microsoft-exit-voice-biometrics-as-google-pulls-back-amid-deepfake-risks/
- DiarizationLM — https://arxiv.org/abs/2401.03506

**Biaya**
- Soniox STT pricing comparison — https://soniox.com/compare/stt/pricing
- AssemblyAI STT pricing — https://assemblyai.com/blog/speech-to-text-api-pricing
- DIY AI STT pricing 2026 — https://diyai.io/ai-tools/speech-to-text/speech-to-text-api-pricing/

**Hukum**
- UU No. 27/2022 (teks) — https://id.wikisource.org/wiki/Undang-Undang_Republik_Indonesia_Nomor_27_Tahun_2022
- SIP Law Firm, Perlindungan Data Biometrik — https://siplawfirm.id/id/publikasi/perlindungan-data-biometrik
- Hukumonline, seluk beluk UU PDP — https://www.hukumonline.com/berita/a/begini-seluk-beluk-pelindungan-data-pribadi-dalam-uu-pdp-lt65e7dbd6a81c4?page=2
