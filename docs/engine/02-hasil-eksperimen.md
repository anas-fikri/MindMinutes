# Hasil Eksperimen Engine (CPU, data Bahasa Indonesia publik)

> Dijalankan 30 Nov 2026 di sandbox 4 vCPU, RAM 15 GB, **tanpa GPU**. Skrip: `engine/experiments/`.
> Ini **bukan** uji pada rekaman rapat perusahaan sendiri. Ini uji pada data publik + simulasi mic jauh untuk memvalidasi arah riset (`01-riset-…`). Angka final tetap harus datang dari PoC dengan rapat nyata.

## Ringkasan

| # | Pertanyaan | Jawaban terukur |
|---|---|---|
| 1 | Seberapa akurat ASR open-source untuk Bahasa Indonesia? | Audio bersih: **WER ~4.8–4.9%** (Whisper-turbo & Qwen3-ASR). Mic jauh: **7.7% (Qwen) vs 12.6% (Whisper)**. Ruangan bergema + banyak suara: **42–55%**, tidak layak tanpa review. |
| 2 | Model ASR mana untuk stack tanpa biaya? | **Qwen3-ASR-1.7B** (Apache-2.0) sebagai utama karena lebih tahan mic jauh. **Whisper-turbo** (MIT) sebagai jalur cepat/cadangan dan untuk timestamp kata. |
| 3 | Bisa jalan tanpa GPU? | Bisa untuk batch. RTF 0.3 (Whisper) / 0.6 (Qwen) di 4 vCPU. GPU tetap disarankan untuk LLM MoM. |
| 4 | Seberapa akurat voiceprint memberi nama? | Bersih: **65% (1 s) → 99.5% (4 s)** per segmen. **Per cluster 6 detik: 100%**. Mic jauh per cluster: **88%**. Berat: **76%**. Nama salah ≤0.7% karena threshold tetap: yang naik adalah "tidak dikenal". |
| 5 | Seberapa pendek ucapan di percakapan nyata (Indonesia)? | Median **1.1 detik**. **77%** giliran <2 detik, dan ini separuh waktu bicara. Ucapan overlap hanya **53%** benar atributnya walau cuma 2 kandidat. |
| 6 | Risiko tersembunyi? | (a) **Halusinasi ASR** di audio bising/tidak jelas (Whisper: "terima kasih", "Jangan lupa like, share, dan subscribe ya!", atau bahasa lain saat deteksi otomatis). (b) **Suara mirip** (cos 0.94) lolos threshold dan salah nama. (c) **Label dataset publik bisa salah** (sample "Indonesian" berisi Tagalog). |
| 7 | Campuran bahasa Indonesia–Inggris? | Paksa bahasa Indonesia: kata/kalimat Inggris tetap tertulis Inggris. Deteksi otomatis **gagal** (Indonesia dikira Melayu/Spanyol). Whisper meng-Inggris-kan kata Indonesia ('bor' → 'board'), Qwen tidak. Frekuensi di rapat kantor diukur di PoC. |
| 8 | Engine end-to-end dengan model sungguhan? | 2 pembicara terdeteksi benar, **86% segmen diberi nama benar** pada percakapan nyata 150 dtk, RTF 0,7 di CPU. Hotwords glosarium terbukti memicu halusinasi → dimatikan. |

**Kesimpulan desain:** diarization → identifikasi **per cluster** dengan threshold + margin → ASR per segmen (Qwen3-ASR) → koreksi LLM → review manusia. Hardware rekam dan audio quality coach adalah tuas akurasi terbesar.

---

## A. ASR Bahasa Indonesia — WER vs kondisi mic

**Data:** FLEURS `id_id` test, 40 kalimat acak (seed 0), 8.1 menit, 796 kata referensi. Kondisi:
- bersih
- **mic jauh**: RIR sintetis RT60 0.6 s, DRR 0 dB, pink noise SNR 15 dB. Kira-kira speakerphone di ruang rapat biasa.
- **berat**: RT60 0.9 s, DRR −3 dB, 4 suara orang lain (babble) SNR 5 dB. Kira-kira ruangan bergema dengan banyak orang bicara bersamaan.

Normalisasi: huruf kecil, tanpa tanda baca. Decoding: beam 5, `language=id`, tanpa VAD.

| Model (self-host, CPU) | Bersih | Mic jauh | Berat | RTF (4 vCPU) |
|---|---|---|---|---|
| Whisper large-v3-turbo (faster-whisper int8) | **4.77%** (CER 1.31%) | **12.56%** (CER 4.43%) | **54.90%** (CER 38.07%) | 0.29–0.32 |
| **Qwen3-ASR-1.7B** (transformers, float32) | **4.90%** (CER 1.53%) | **7.66%** (CER 3.20%) | **42.21%** (CER 25.73%) | 0.57–0.68 |

Rincian error (% dari kata referensi):

| Model | Kondisi | Substitusi | Hilang (deletion) | Sisipan |
|---|---|---|---|---|
| Whisper-turbo | Bersih | 3.8% | 0.5% | 0.5% |
| Whisper-turbo | Mic jauh | 10.3% | 1.3% | 1.0% |
| Whisper-turbo | Berat | 28.8% | **23.5%** | 2.6% |
| Qwen3-ASR | Bersih | 3.4% | 0.8% | 0.8% |
| Qwen3-ASR | Mic jauh | 5.8% | 1.0% | 0.9% |
| Qwen3-ASR | Berat | 33.0% | **4.8%** | 4.4% |

**Pola error yang terlihat:**
- **Bersih:** salah fonetis kecil, misalnya "ski"→"segi", "pendakian"→"pendagian", "sepatu"→"sebatu", "semenanjung"→"semenang hujung". Jenis ini bisa banyak dibantu koreksi LLM + glosarium.
- **Berat:** kalimat hilang, dan muncul **halusinasi**. Satu kalimat utuh jadi "terima kasih" (artefak Whisper yang sudah dikenal pada audio bising). Kalimat lain dikarang ulang dengan teks yang lancar tapi salah ("…meminta sahabat untuk mencinta baik…"). Teks yang lancar tapi palsu adalah risiko terbesar untuk MoM. Mitigasinya: VAD, filter halusinasi (no-speech prob, compression ratio, avg logprob), sorotan confidence rendah di UI, dan tautan wajib ke audio sumber.

**Arti untuk produk:**
- **Qwen3-ASR-1.7B lebih tahan kondisi ruang rapat.** Di audio bersih kedua model setara (4.8% vs 4.9%). Di mic jauh, Qwen 39% lebih rendah error-nya (7.7% vs 12.6%). Di kondisi berat, Qwen jauh lebih jarang "menelan" kalimat (hilang 4.8% vs 23.5%). Konsekuensinya: Qwen 2x lebih lambat di CPU (RTF ~0.6 vs ~0.3), dan **forced aligner Qwen tidak mendukung Bahasa Indonesia**, jadi tidak ada timestamp per kata. Pipeline harus **diarization dulu, lalu ASR per segmen**.
- Angka bersih Whisper (4.8%) konsisten dengan literatur Whisper large-v3 di FLEURS Indonesia (6.5–7.7%). Selisihnya wajar karena sampel 40 kalimat dan normalisasi yang berbeda.
- Mic jauh yang wajar membuat error **2.6x** lebih buruk. Ruangan bergema + banyak suara membuat transkrip tidak layak tanpa review. Ini sejalan dengan riset: **kualitas audio/hardware adalah tuas terbesar**, dan audio quality coach di UI punya alasan kuat.
- **Kapasitas server tanpa GPU** (estimasi dari RTF): Whisper-turbo 1 jam audio ≈ 19 menit, Qwen3-ASR ≈ 36 menit di 4 vCPU. Untuk 217 jam audio/bulan: Whisper ±70 jam-proses/bulan (±2.3 jam/hari), Qwen ±130 jam-proses/bulan (±4.3 jam/hari). Keduanya masih masuk untuk satu server CPU di mode batch. GPU membuatnya jauh lebih cepat dan diperlukan untuk LLM MoM. Catatan: CPU sandbox adalah Xeon generasi baru dengan AMX/AVX-512, CPU lama bisa 2–3x lebih lambat, dan angka ini belum termasuk diarization & LLM.

## B. Identifikasi pembicara (voiceprint) — durasi, mic, roster tertutup

**Data:** LibriVox-Indonesia, 8 pembaca berlabel (pembaca `2792` di-exclude, lihat catatan suara mirip). **Model:** WeSpeaker ResNet34-LM (ONNX, CPU).

**Protokol (meniru rapat):**
- Tiap pembaca di-enroll **30 detik audio bersih**.
- Per trial, 6 pembaca jadi peserta terdaftar (*closed roster*) dan 2 sisanya jadi "orang asing" tak terdaftar. Ada 30 trial acak.
- Potongan uji 1/2/4/8 detik diambil dari audio terpisah, dalam tiga kondisi: bersih, mic jauh (RT60 0.6 s + noise SNR 15 dB), dan berat (RT60 0.9 s + 4 suara orang lain SNR 5 dB). Enrollment selalu bersih, sehingga ada channel mismatch seperti di dunia nyata.
- **Satu threshold global** (titik EER pada uji bersih 4 detik = 0.606): skor di bawah threshold diberi label "tidak dikenal".

### B.1 Per segmen (tiap potongan dicocokkan sendiri)

| Kondisi | Durasi | EER | Nama benar | **Nama salah** | Tidak dikenal | Orang asing diberi nama |
|---|---|---|---|---|---|---|
| Bersih | 1 s | 6.0% | 65.4% | 0.5% | 34.1% | 0.5% |
| Bersih | 2 s | 1.7% | 89.2% | 0.3% | 10.5% | 0.5% |
| Bersih | 4 s | 0.2% | 99.5% | 0.3% | 0.2% | 1.5% |
| Bersih | 8 s | 0.0% | 100% | 0.0% | 0.0% | 0.9% |
| Mic jauh | 1 s | 13.0% | 16.0% | 0.3% | 83.7% | 0.3% |
| Mic jauh | 2 s | 9.6% | 52.1% | 0.0% | 47.9% | 0.0% |
| Mic jauh | 4 s | 6.1% | 78.2% | 0.7% | 21.1% | 0.7% |
| Mic jauh | 8 s | 3.5% | 87.7% | 0.3% | 11.9% | 0.8% |
| Berat | 1 s | 25.0% | 1.3% | 0.0% | 98.7% | 0.0% |
| Berat | 2 s | 19.2% | 10.5% | 0.0% | 89.5% | 0.0% |
| Berat | 4 s | 16.7% | 35.8% | 0.0% | 64.2% | 0.0% |
| Berat | 8 s | 13.6% | 56.8% | 0.0% | 43.3% | 0.0% |

### B.2 Per cluster (rata-rata embedding k potongan × 2 detik dari orang yang sama)

| Kondisi | k=1 (2 s) | k=3 (6 s) | k=10 (20 s) | k=30 (60 s) | Nama salah (maks.) |
|---|---|---|---|---|---|
| Bersih | 88.0% | **100%** | 100% | 100% | 0.5% |
| Mic jauh | 50.7% | 84.2% | **88.3%** | 88.3% | 0.2% |
| Berat | 10.5% | 43.8% | 73.4% | **75.6%** | 0.0% |

(Angka = % potongan/cluster yang diberi **nama benar**. Sisanya hampir seluruhnya "tidak dikenal".)

### B.3 Catatan suara mirip (dari run pertama, sebelum exclude)

Run pertama memakai 9 pembaca dan menemukan anomali: **16.7% "orang asing" diberi nama orang lain** secara konsisten. Penelusuran menunjukkan pembaca `2792` dan `3232` punya kemiripan suara **0.94**, sedangkan pasangan lain ≤0.62. Kemungkinan besar itu orang yang sama dengan dua ID. Setiap kali satu terdaftar dan yang lain jadi "orang asing", sistem dengan yakin memberi nama yang salah.

Di kantor nyata, kasus serupa bisa muncul dari saudara kandung, suara mirip, atau orang yang sama dengan dua akun. **Threshold tidak melindungi dari kasus ini.** Perlindungannya adalah: roster hanya peserta yang diundang, aturan margin (skor kandidat #1 harus jauh di atas #2), dan tombol "Ini bukan saya" di UI.

### B.4 Arti untuk produk

1. **Durasi adalah segalanya.** Di audio bersih, nama benar per segmen naik dari 65% (1 s) ke 99.5% (4 s). Dikaitkan dengan bagian C (77% giliran bicara <2 s), identifikasi per segmen tidak cukup.
2. **Identifikasi per cluster menang besar.** Cukup 6 detik suara gabungan (3×2 s) untuk 100% di audio bersih. Ini memvalidasi desain "diarization dulu, beri nama per cluster".
3. **Mic jauh tidak membuat nama salah, tapi membuat banyak "tidak dikenal".** Dengan threshold tetap, sistem *gagal aman*: nama salah ≤0.7% di semua kondisi, tapi di kondisi berat 24–44% cluster tetap tak bernama. UI harus siap dengan banyak "Pembicara n" di ruangan buruk.
4. **Jangan memaksa nama.** Kalau sistem dipaksa memilih nama (closed-set tanpa threshold), akurasinya terlihat tinggi di atas kertas (72–100%), tapi di kondisi berat 1 dari 4 ucapan 1-detik akan diberi nama yang salah.
5. **Hardware tetap tuas utama.** Cluster 60 detik: bersih 100%, mic jauh 88%, berat 76%.

## C. Percakapan nyata Bahasa Indonesia — seberapa pendek giliran bicara?

**Data:** DataHive Indonesian Conversations sample (CC BY 4.0): percakapan telepon spontan, setiap peserta di channel terpisah. Ground truth "siapa bicara kapan" diambil dari VAD per channel (Silero, via faster-whisper).

> **Koreksi data (30 Nov 2026):** sample berlabel "Indonesian" ini ternyata **tercampur**. Metadata negara dan deteksi bahasa menunjukkan 4 percakapan dari **Filipina (bahasa Tagalog)** dan 1 dari Nigeria. Angka di bawah memakai **6 percakapan dari Indonesia saja** (id_000003/4/6/8/9/10, ±55 menit). Angka campuran 11 percakapan (pola sama: median 1.19 s, 74.8% <2 s) disimpan di `conversation.json` sebagai jejak.

| Metrik (6 percakapan Indonesia) | Hasil |
|---|---|
| Total giliran/segmen bicara | 1.247 |
| **Median durasi segmen** | **1.12 detik** |
| Segmen < 1 detik | **44.6%** |
| Segmen < 2 detik | **77.4%** |
| Porsi waktu bicara di segmen < 2 detik | **51.3%** |
| Overlap (dua channel aktif bersamaan, VAD-based) | 4.1–10.6% per percakapan |

**Atribusi pada mono mix (simulasi 1 mic, 2 kandidat).** Voiceprint tiap peserta di-enroll 30 detik dari channel-nya sendiri (bersih). Lalu setiap segmen diambil dari campuran mono L+R dan dicocokkan ke **dua** kandidat saja (tebakan acak = 50%).

| Durasi segmen | n | Akurasi |
|---|---|---|
| < 1 s | 403 | **65.3%** |
| 1–2 s | 321 | 85.4% |
| 2–4 s | 175 | 99.4% |
| ≥ 4 s | 43 | 100% |
| **Semua** | 942 | **80.0%** |
| Segmen tanpa overlap | 664 | 91.3% |
| **Segmen dengan overlap (>30% durasi)** | 278 | **53.2%** |

**Arti untuk produk:**

- Lebih dari tiga perempat giliran bicara orang Indonesia dalam percakapan spontan **lebih pendek dari 2 detik**, dan itu separuh waktu bicara. Voiceprint per-segmen tidak punya cukup sinyal untuk sebagian besar ucapan.
- Identitas ucapan pendek harus **diwariskan dari cluster diarization** (ucapan panjang orang yang sama), bukan ditebak sendiri-sendiri.
- Ucapan yang **overlap** hanya benar 53%, nyaris acak walau cuma 2 kandidat. Di rapat 6–8 orang akan lebih rendah. Karena itu UI wajib punya penanda "bicara bersamaan" dan review queue.
- Audio ini telepon, satu perangkat per orang. Ruang rapat dengan satu mic akan lebih berat lagi.

## D. Campuran bahasa Indonesia–Inggris (probe kualitatif)

**Data:** 260 potongan acak (2–12 detik, satu pembicara per channel) dari 6 percakapan DataHive asal Indonesia. Tidak ada transkrip referensi, jadi ini **probe kualitatif**, bukan benchmark WER. Konfigurasi: Whisper-turbo dan Qwen3-ASR, masing-masing dengan bahasa **dipaksa Indonesia** vs **deteksi otomatis**. Data mentah: `engine/experiments/results/codeswitch_probe_id.json`.

| Temuan | Bukti | Keputusan |
|---|---|---|
| Kata Inggris jarang di obrolan santai | 10/260 potongan terdeteksi berisi token Inggris. Yang benar-benar Inggris hanya "chat" dan "order", sisanya positif palsu (tawa "he he he", partikel daerah "we", "no"). | Frekuensi campuran bahasa di **rapat kantor** harus diukur di PoC. Obrolan telepon santai bukan proksi yang baik. |
| Bahasa dipaksa Indonesia **tetap menulis kata Inggris apa adanya** | "di chat", "lagi order mesin…" ditulis Inggris oleh kedua model. Pada data Filipina, kalimat Inggris utuh ("Yeah, you're saying something. Go ahead please") tetap tertulis Inggris walau bahasa dipaksa. | **Paksa bahasa Indonesia** di semua rapat. Campuran bahasa tetap terjaga. |
| Deteksi bahasa otomatis **tidak bisa dipercaya** | Qwen otomatis melabeli 8/10 potongan Indonesia sebagai **Melayu** dan menulis ejaan Malaysia ("lima **minit**" alih-alih "menit"). Whisper otomatis menghasilkan bahasa Spanyol/Portugis/Inggris palsu ("Nuestra parte dice que no"). | Deteksi otomatis **dimatikan** |
| Whisper cenderung **meng-Inggris-kan** kata Indonesia | "mesin **bor**" → "mesin **board**". "bensin campur" → "bencini nyambur". Qwen benar untuk keduanya. | Satu alasan lagi Qwen3-ASR jadi ASR utama. Koreksi glosarium tidak boleh mengubah kata ke Inggris tanpa entri glosarium. |
| Halusinasi frasa YouTube | Whisper (dipaksa id): **"Jangan lupa like, share, dan subscribe ya."** pada 2/260 potongan (0.8%): tawa dan ucapan tidak jelas. Qwen menulis "hehehehehe" untuk tawa yang sama. | Filter frasa halusinasi (kebijakan AI §3.7) |

## E. Engine end-to-end dengan model lokal sungguhan (smoke test)

**Skrip:** `engine/experiments/pipeline_e2e_datahive.py`. Data: 150 detik percakapan DataHive asal Indonesia (2 pembicara).
- Voiceprint di-enroll dari ±30 detik ucapan bersih tiap pembicara, diambil **sebelum** potongan uji.
- Rapat dikirim sebagai mono mix (simulasi 1 mic) dalam 30 potongan 5 detik lewat API engine, persis seperti perekam.
- Worker: Silero VAD → diarization baseline (embedding WeSpeaker + clustering) → identifikasi vault → Whisper-turbo (`id`) → rule engine.

| Metrik | Hasil |
|---|---|
| Waktu proses (4 vCPU, tanpa GPU) | 105 detik untuk 150 detik audio (RTF ≈ 0,7, termasuk diarization) |
| Jumlah pembicara terdeteksi | **2 (benar)** |
| Segmen yang diberi nama lewat voiceprint | 28/28 |
| **Nama benar per segmen** | **24/28 = 86%** (dinilai terhadap channel dominan) |

**Temuan kritis: glosarium sebagai hotwords memicu halusinasi** (uji A/B pada audio identik):

| Petunjuk glosarium | Segmen 0,2 dtk | Segmen 5,8 dtk |
|---|---|---|
| Aktif (`hotwords`) | "**POD Rungkut Surabaya** aktif telepon aring liana" | "**POD Rungkut Surabaya**" |
| Mati | "Kudu nekwe aktif telpon aring liya nekwe" | "Terima kasih." (ditandai `isolated_short_phrase`) |

Keputusan teknis: **`MM_ASR_GLOSSARY_HINT=0` sebagai default**. Glosarium hanya untuk koreksi pasca-ASR (aturan). Dikunci dengan tes `test_glossary_not_injected_into_asr_by_default`.

Catatan lain:
- Pembicara menyisipkan **bahasa Jawa** ("kudu", "nekwe"), jadi campuran bahasa bukan hanya Inggris.
- 4 nama salah berasal dari diarization baseline (giliran pendek ikut cluster yang salah). Pengganti produksi: pyannote community-1 / Nemotron.

---

## Keterbatasan

| Keterbatasan | Dampak terhadap angka |
|---|---|
| FLEURS = kalimat dibacakan, bukan rapat spontan | WER rapat nyata akan lebih tinggi (riset: spontan ≈ 1.7–2x bacaan) |
| Mic jauh disimulasikan (RIR sintetis + noise), bukan rekaman ruang rapat asli | Arah tren valid, angka absolut perlu dikonfirmasi di PoC |
| Sampel kecil: 40 kalimat (ASR), 8 pembaca (speaker ID), 11 percakapan | Interval kepercayaan lebar. Selisih kecil antar-model tidak signifikan. |
| LibriVox: 7 dari 8 pembaca enroll & uji dari buku/sesi yang sama | Speaker ID kondisi bersih **optimistis**. Lintas hari/perangkat di kantor akan lebih sulit. |
| DataHive = telepon, satu perangkat per orang, hanya 2 kandidat | Atribusi mono-mix adalah **batas atas**. Rapat 6–8 orang lebih sulit. |
| Label dataset DataHive tercampur (Tagalog/Nigeria) | Sudah dikoreksi: bagian C & D memakai 6 percakapan asal Indonesia saja (±55 menit) |
| Probe campuran bahasa tanpa transkrip referensi | Kualitatif. Frekuensi & akurasi istilah Inggris di rapat kantor harus diukur di PoC. |
| Tidak menguji diarization end-to-end (pyannote butuh token HF; Nemotron butuh GPU NVIDIA) | Ground truth cluster diasumsikan sempurna di B.2. Error diarization nyata akan menambah error. |
| RTF diukur di Xeon 4 vCPU dengan AMX/AVX-512 | CPU lama bisa 2–3x lebih lambat |

## Atribusi data & model

- FLEURS (Google), CC BY 4.0
- LibriVox-Indonesia (indonesian-nlp), rekaman domain publik LibriVox
- DataHive Indonesian Conversations sample, CC BY 4.0
- WeSpeaker ResNet34-LM (VoxCeleb), CC BY 4.0
- Whisper large-v3-turbo (OpenAI), MIT. Qwen3-ASR-1.7B (Alibaba Qwen), Apache-2.0
