# Hasil Eksperimen Engine (CPU, data Bahasa Indonesia publik)

> Dijalankan 30 Nov 2026 di sandbox 4 vCPU, RAM 15 GB, **tanpa GPU**. Skrip: `engine/experiments/`.
> Ini **bukan** uji pada rekaman rapat perusahaan sendiri. Ini uji pada data publik + simulasi mic jauh untuk memvalidasi arah riset (`01-riset-…`). Angka final tetap harus datang dari PoC dengan rapat nyata.

{{RINGKASAN}}

---

## A. ASR Bahasa Indonesia — WER vs kondisi mic

{{ASR}}

## B. Identifikasi pembicara (voiceprint) — durasi, mic, roster tertutup

{{SPK}}

## C. Percakapan nyata Bahasa Indonesia — seberapa pendek giliran bicara?

**Data:** DataHive Indonesian Conversations sample (CC BY 4.0). 11 percakapan telepon spontan, total ~3 jam, setiap peserta di channel terpisah. Ground truth "siapa bicara kapan" diambil dari VAD per channel (Silero, via faster-whisper).

| Metrik | Hasil |
|---|---|
| Total giliran/segmen bicara | 3.842 |
| **Median durasi segmen** | **1.19 detik** |
| Segmen < 1 detik | **42.1%** |
| Segmen < 2 detik | **74.8%** |
| Porsi waktu bicara di segmen < 2 detik | **48.8%** |
| Overlap (dua channel aktif bersamaan, VAD-based) | 1.0–11.2% per percakapan |

Catatan: metadata DataHive sendiri melaporkan overlap 9–22% dengan definisi yang tidak dijelaskan. Angka VAD di atas adalah definisi kami (frame 10 ms, kedua channel aktif ÷ frame ada suara).

**Atribusi pada mono mix (simulasi 1 mic, 2 kandidat).** Voiceprint tiap peserta di-enroll 30 detik dari channel-nya sendiri (bersih). Lalu setiap segmen diambil dari campuran mono L+R dan dicocokkan ke **dua** kandidat saja (tebakan acak = 50%).

| Durasi segmen | n | Akurasi |
|---|---|---|
| < 1 s | 1.312 | **72.6%** |
| 1–2 s | 1.105 | 88.1% |
| 2–4 s | 726 | 96.4% |
| ≥ 4 s | 126 | 96.0% |
| **Semua** | 3.269 | **84.1%** |
| Segmen tanpa overlap | 2.415 | 91.8% |
| **Segmen dengan overlap (>30% durasi)** | 854 | **62.2%** |

**Arti untuk produk:**

- Tiga perempat giliran bicara orang Indonesia dalam percakapan spontan **lebih pendek dari 2 detik**. Voiceprint per-segmen secara fisik tidak punya cukup sinyal untuk sebagian besar ucapan.
- Identitas ucapan pendek harus **diwariskan dari cluster diarization** (ucapan panjang orang yang sama), bukan ditebak sendiri-sendiri.
- Bahkan dengan hanya 2 kandidat, ucapan yang **overlap** cuma benar 62%. Di rapat 6–8 orang angkanya akan lebih rendah. Inilah alasan UI wajib punya penanda "bicara bersamaan" dan review queue.
- Audio ini telepon, satu perangkat per orang. Ruang rapat dengan satu mic akan lebih berat lagi.

---

## Keterbatasan

{{CAVEATS}}

## Atribusi data & model

- FLEURS (Google), CC BY 4.0
- LibriVox-Indonesia (indonesian-nlp), rekaman domain publik LibriVox
- DataHive Indonesian Conversations sample, CC BY 4.0
- WeSpeaker ResNet34-LM (VoxCeleb), CC BY 4.0
- Whisper large-v3-turbo (OpenAI), MIT. Qwen3-ASR-1.7B (Alibaba Qwen), Apache-2.0
