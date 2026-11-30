# Kebijakan Minimalisasi AI (D-006)

> Status: v0.1, 30 Nov 2026.
> Prinsipnya: **logika dulu, AI lokal bila terpaksa, AI generatif hanya opsional dan diberi potongan minimum.** Tidak ada komponen yang mengirim isi rapat keluar server.

## 1. Tiga kelas komponen

| Kelas | Definisi | Aturan |
|---|---|---|
| **L — Logika deterministik** | Aturan, kamus, regex, pencocokan string, template. Hasilnya bisa dijelaskan dan diulang 100%. | Pilihan pertama untuk semua langkah yang bisa diselesaikan dengan aturan |
| **P — AI persepsi lokal** | Model yang mengubah sinyal suara jadi teks/label: VAD, ASR, diarization, speaker embedding. Model ini **tidak menalar isi rapat** dan tidak belajar dari data kita. | Hanya bila tidak ada alternatif logika (memang tidak ada untuk suara → teks). Wajib lokal, offline, versi terkunci. |
| **G — AI generatif lokal** | LLM yang membaca teks dan menghasilkan teks baru (ringkasan naratif, ekstraksi bebas). | **Nonaktif secara default.** Aktif per rapat hanya dengan persetujuan seluruh peserta, tidak untuk rapat rahasia, dan **hanya menerima potongan terpilih**, bukan transkrip penuh. |

## 2. Klasifikasi setiap langkah pipeline

| Langkah | Kelas | Implementasi | Melihat isi rapat? |
|---|---|---|---|
| Rekam, buffer, enkripsi | L | Web Audio + chunk terenkripsi | Tidak (audio dienkripsi) |
| Metrik kualitas audio (level, SNR, clipping) | L | DSP sederhana (RMS, estimasi noise floor) | Tidak |
| Deteksi ucapan (VAD) | P | Silero VAD (ONNX, lokal) | Audio saja |
| Diarization (siapa = orang yang sama) | P | pyannote community-1 / Nemotron 3 (lokal) | Audio saja |
| Speaker embedding & pencocokan voiceprint | P + L | WeSpeaker (lokal) + cosine, threshold, margin (logika) | Audio saja |
| Transkripsi (ASR) | P | Qwen3-ASR-1.7B / Whisper-turbo (lokal), bahasa dipaksa Indonesia, **tanpa** petunjuk glosarium (terbukti memicu halusinasi istilah) | **Ya** (tak terhindarkan) |
| Filter halusinasi ASR | **L** | Bahasa dipaksa `id` + daftar frasa halusinasi + ambang sinyal ASR (bagian 3.7) | Teks |
| Koreksi glosarium & istilah Inggris | **L** | Kamus varian → kanonik + fuzzy match fonetik (bagian 3.1) | Teks |
| Angka, mata uang, tanggal (ITN) | **L** | Tata bahasa angka ID/EN + `dateparser` (BSD-3) untuk tanggal absolut & ungkapan Inggris + **aturan relatif Bahasa Indonesia buatan sendiri** (bagian 3.5) | Teks |
| Saran nama dari sebutan ("Pak Budi, silakan") | **L** | Regex sapaan + roster (bagian 3.4) | Teks |
| Kandidat keputusan | **L** | Leksikon dwibahasa + tombol "Tandai Keputusan" | Teks |
| Kandidat action item + PIC + tenggat | **L** | Pola dwibahasa + resolusi pemilik + `dateparser` (bagian 3.2) | Teks |
| Susun MoM | **L** | Template terstruktur (header, peserta, agenda, keputusan, tugas, catatan) | Teks |
| Prioritas review queue | **L** | Skor aturan (dampak × ketidakpastian) | Metadata |
| Consent, retensi, akses, DSR, audit | **L** | Policy engine | Metadata |
| Ringkasan naratif per agenda | G (opsional) | LLM lokal (Qwen3-8B, llama.cpp/vLLM) | Hanya potongan terpilih |
| Peningkatan recall action item | G (opsional) | LLM lokal pada kandidat yang skornya tanggung | Hanya potongan kandidat |

**Hasilnya:** dalam konfigurasi default, satu-satunya model yang "mendengar/membaca" isi rapat adalah **ASR lokal**. Semua pemahaman isi (keputusan, tugas, PIC, tanggal) dikerjakan oleh **aturan yang bisa diaudit** + **konfirmasi manusia**.

## 3. Desain aturan (bisa diimplementasikan tanpa AI)

### 3.1 Koreksi glosarium (dwibahasa)

1. **Peta varian eksak** (case-insensitive, batas kata), dikelola admin. Contoh: `dedlain|dedline|ded line → deadline`, `folo ap|follow ap|folow up → follow up`, `a w b|awb → AWB`, `lain hol|lainhaul → linehaul`, `pi o di → POD`.
2. **Fuzzy fonetik** untuk token yang tidak ada di leksikon ID/EN. Normalisasi fonetik sederhana (`c→k` sebelum a/o/u, `q→k`, `v→f`, `z→s`, `ph→f`, `kh→h`, huruf ganda → tunggal), lalu skor Jaro-Winkler ke entri glosarium. Ganti hanya bila skor ≥0.92 **dan** kandidat terbaik unik. Kalau tidak, jadikan item review.
3. **Tidak pernah** mengubah angka, dan tidak mengubah nama orang kecuali ke nama yang ada di roster rapat.
4. Setiap koreksi otomatis dicatat (asli → hasil) dan tampil sebagai garis bawah halus di UI. Arahkan kursor untuk melihat teks asli.

### 3.2 Kandidat action item

| Fitur | Pola (contoh, ID / EN) | Bobot |
|---|---|---|
| Pemicu komitmen | `saya akan|nanti saya|biar saya|saya yang|gue yang|aku yang` / `I'll|I will|I can|let me` | +2 |
| Pemicu permintaan | `tolong|mohon|minta|bisa (nggak|gak)|harus|perlu|segera` / `can you|could you|please|need to|make sure` | +2 |
| Penanda tugas | `follow up|PIC|action item|to-do|deliverable|kirim|siapkan|cek|update` | +1 |
| Tenggat | `besok|lusa|hari ini|Senin..Minggu|minggu depan|akhir bulan|tanggal \d+|EOD|by Friday|next week|ASAP` → parser tanggal (3.5) relatif ke tanggal rapat | +2 |
| Penanda manual | Tombol "Tandai Tugas" ditekan dalam ±30 detik | +3 |

**Resolusi PIC:**
- Orang pertama (`saya/aku/gue/I`) → pembicara segmen.
- Disapa dengan nama (`Pak Budi, tolong…` / `Budi, can you…`) → orang di roster yang disebut.
- `kita/we` → tanpa PIC (wajib diisi di review).

Skor ≥4 masuk review queue sebagai **kandidat** (gaya saran). Tidak ada yang terbit tanpa konfirmasi manusia.

### 3.3 Kandidat keputusan

Leksikon: `diputuskan|disepakati|sepakat|deal ya|oke kita jalan|fix ya|final|setuju` / `agreed|decided|let's go with|approved|final`. Ditambah tombol **"Tandai Keputusan"** dari notulis (±30 detik). Kandidat dari leksikon saja tampil sebagai saran. Kandidat dari tombol tampil sebagai entri yang tinggal dirapikan.

### 3.4 Saran nama dari sebutan

- Pola sapaan: `(Pak|Bu|Bapak|Ibu|Mas|Mbak|Kak|Bang|Mr\.?|Ms\.?)? <nama-roster>` di **akhir** segmen + penanda giliran (`silakan|monggo|gimana|bagaimana|go ahead|what do you think`). Bila giliran berikutnya dari cluster berbeda, cluster itu mendapat **saran** nama tersebut.
- Bukti ini **lemah**. Tidak pernah menimpa voiceprint berkeyakinan tinggi. Butuh ≥2 kejadian konsisten untuk tampil sebagai saran. Sumber di UI: `name_mention`.

### 3.5 Parser tanggal relatif (diuji 30 Nov 2026)

`dateparser` 1.5.1 diuji dengan tanggal rapat Senin 30 Nov 2026:

| Ungkapan | Hasil `dateparser` | Perlu aturan sendiri? |
|---|---|---|
| besok, tomorrow | 1 Des ✓ | Tidak |
| tanggal 5 Desember, 5 Des | 5 Des ✓ | Tidak |
| by Friday, next Monday | 4 Des / 7 Des ✓ | Tidak |
| "…paling lambat hari Jumat ya" (dalam kalimat) | Jumat 4 Des ✓ | Tidak |
| lusa, Jumat depan, minggu depan, akhir bulan, 3 hari lagi, dua minggu lagi, end of month | **gagal (None)** | **Ya** |

Aturan tambahan (tabel kecil, deterministik):
- `lusa` = +2 hari
- `N hari/minggu/bulan lagi` (angka atau kata `satu…dua belas`)
- `<hari> depan` = hari itu di minggu berikutnya
- `minggu depan` = Senin minggu berikutnya (bisa dikonfigurasi)
- `akhir minggu` = Jumat
- `akhir bulan` / `end of month` = hari kerja terakhir bulan berjalan
- `awal bulan depan` = hari kerja pertama bulan berikutnya
- `EOD` = hari ini, `EOW` = Jumat

Hasil selalu tampil sebagai saran tanggal yang bisa diedit di kartu tugas.

### 3.6 MoM berbasis template

```
Judul, tanggal, lokasi            ← kalendar / input
Peserta hadir (persetujuan ✓)     ← consent check-in
Agenda                            ← deskripsi undangan (daftar berpoin) / input
Keputusan                         ← kandidat 3.3 yang dikonfirmasi
Tugas (PIC, tenggat, sumber)      ← kandidat 3.2 yang dikonfirmasi
Angka penting                     ← regex nominal/persen/no. dokumen di segmen bertanda
Catatan tambahan                  ← input notulis
[Opsional] Ringkasan naratif      ← kelas G, berlabel "AI lokal"
```

### 3.7 Filter halusinasi ASR (aturan, diuji 30 Nov 2026)

ASR lokal bisa "mengarang" teks pada potongan yang tidak jelas. Temuan probe pada percakapan nyata:
- Whisper dengan bahasa dipaksa `id` menghasilkan **"Jangan lupa like, share, dan subscribe ya!"** di 3 dari 23 potongan, dan pada uji bising mengubah kalimat utuh jadi **"terima kasih"**.
- Dengan deteksi bahasa otomatis, potongan Indonesia yang pendek/tidak jelas malah ditranskrip sebagai **bahasa Rusia/Spanyol**.

Aturan (deterministik, berjalan sebelum rule engine lain):
1. **Bahasa ASR dipaksa** ke `id` (Whisper) / `Indonesian` (Qwen3-ASR). Deteksi bahasa otomatis tidak dipakai.
2. **Daftar frasa halusinasi** (dikelola admin, bisa ditambah dari koreksi notulis): `jangan lupa like|share|subscribe`, `terima kasih telah menonton`, `terima kasih sudah menonton`, `subtitle oleh|by`, `amara.org`, `like and subscribe`. Segmen yang **seluruhnya** cocok dibuang. Yang sebagian cocok ditandai `needs_review`.
3. **Ambang sinyal ASR:** `no_speech_prob` tinggi + `avg_logprob` rendah, atau `compression_ratio` > 2.4 (teks berulang), → segmen ditandai berisiko, tidak masuk kandidat MoM, dan tampil dengan penanda di UI.
4. Segmen 1 kata yang terisolasi ("terima kasih", "oke") di wilayah yang VAD-nya lemah → `needs_review`.

## 4. Aturan untuk komponen AI (kelas P dan G)

| # | Aturan |
|---|---|
| A1 | Semua model berjalan di server internal. **Egress jaringan diblok** untuk proses inferensi (`HF_HUB_OFFLINE=1`, firewall). Bobot model diunduh sekali, diverifikasi checksum, versi dikunci. |
| A2 | Tidak ada pelatihan/fine-tune memakai data rapat **tanpa persetujuan terpisah** (`model_training`). |
| A3 | Kelas G default **OFF**. Toggle per rapat oleh organizer, butuh persetujuan `local_ai_summary` dari **semua** peserta, otomatis **dilarang** untuk `sensitivity=confidential`. |
| A4 | Kelas G hanya menerima: agenda + segmen bertanda/kandidat (±1 segmen konteks). Transkrip penuh tidak pernah dikirim. Prompt & output disimpan lokal dengan retensi yang sama dengan transkrip. |
| A5 | Output G selalu berlabel **"AI lokal"** dan berstatus draf sampai dikonfirmasi manusia |
| A6 | Setiap rapat menampilkan **badge penggunaan AI**: "Transkripsi lokal · Tanpa AI generatif" (default) atau "Transkripsi lokal · Ringkasan AI lokal" |
| A7 | Lisensi model dicek sebelum dipakai (lihat `engine/README.md`). Non-komersial dilarang. |

## 5. Kapan AI generatif boleh dipertimbangkan (kriteria terukur di PoC)

Aktifkan opsi G hanya jika, setelah memakai tombol tandai + aturan, PoC menunjukkan:
- recall action item < **85%**, atau
- waktu review per jam rapat > **10 menit**.

Itu pun tetap opsional per rapat. Bila aturan sudah memenuhi target, opsi G tidak perlu dibangun.

## 6. Dampak ke produk

| Aspek | Dengan LLM penuh | Dengan kebijakan ini |
|---|---|---|
| Privasi | LLM membaca seluruh rapat | Hanya ASR lokal yang membaca. Pemahaman isi lewat aturan + manusia. |
| Kualitas ringkasan | Naratif otomatis | Terstruktur (keputusan & tugas). Naratif opsional. |
| Usaha notulis | Lebih sedikit, tapi harus memeriksa halusinasi | Menekan tombol "Tandai" saat rapat + review kandidat |
| Server | Butuh GPU untuk LLM | **CPU cukup** untuk default (ASR batch). GPU hanya bila opsi G dipakai. |
| Auditabilitas | Sulit dijelaskan | Setiap kandidat punya alasan (pola yang cocok) |
