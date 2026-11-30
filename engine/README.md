# engine/ — Layanan headless MindMinutes

Pipeline (ruang rapat dulu, D-005):

```
consent gate → capture → VAD → diarization → identifikasi per cluster (consent-gated, threshold + margin)
            → ASR per segmen (glosarium dwibahasa sebagai context/hotwords)
            → RULE ENGINE (koreksi glosarium, tanggal, kandidat keputusan/tugas + PIC, saran nama dari sebutan, template MoM)
            → store → review manusia → publish
            [opsional, default OFF] LLM lokal hanya untuk potongan bertanda
```

Ditambah policy/consent engine, vault biometrik, dan audit log. Kebijakan AI: `docs/architecture/01-kebijakan-minimalisasi-ai.md` (D-006).

Target: **self-hosted, open-source, tanpa biaya berulang** (D-001). Semua model berjalan **offline** di server internal.

| Fungsi | Kelas | Komponen | Lisensi | Catatan |
|---|---|---|---|---|
| ASR (utama) | AI persepsi | **Qwen3-ASR-1.7B** | Apache-2.0 | Diuji: WER 4.9% bersih / **7.7% mic jauh**, RTF 0.6 CPU. Forced aligner **tidak** mendukung Indonesia, jadi ASR per segmen hasil diarization. Glosarium via `context`. |
| ASR (cepat/cadangan) | AI persepsi | Whisper large-v3-turbo (faster-whisper) | MIT | Diuji: WER 4.8% / 12.6%, RTF 0.3 CPU. Timestamp kata bawaan. Glosarium via `hotwords`. |
| VAD | AI persepsi | Silero VAD (ONNX) | MIT | — |
| Diarization | AI persepsi | pyannote community-1 | CC BY 4.0 (gated, gratis) | Atribusi wajib |
| Diarization | AI persepsi | NVIDIA Nemotron 3 Diarization | OpenMDW-1.1 | Maks. 8 pembicara, butuh GPU NVIDIA |
| Diarization | — | ~~DiariZen~~ | **CC BY-NC 4.0** | **Non-komersial**, dilarang di produksi |
| Speaker embedding | AI persepsi | WeSpeaker ResNet34-LM | CC BY 4.0 | Diuji di `experiments/` |
| Pencocokan voiceprint | Logika | cosine + threshold + margin | — | — |
| Koreksi glosarium ID–EN | Logika | Peta varian + fuzzy fonetik (Jaro-Winkler) | — | — |
| Tanggal & angka | Logika | `dateparser` + aturan relatif Indonesia + tata bahasa angka | BSD-3 | `dateparser` gagal untuk "lusa", "minggu depan", "akhir bulan" (diuji), sehingga perlu aturan sendiri |
| Kandidat keputusan/tugas, PIC | Logika | Pola dwibahasa + tombol Tandai | — | — |
| Template MoM | Logika | Template terstruktur | — | — |
| Ringkasan naratif (opsional) | AI generatif | Qwen3-8B lokal (llama.cpp / vLLM) | Apache-2.0 | **Default OFF**, butuh persetujuan semua peserta, input dibatasi |

Kontrak ke UI: `docs/architecture/00-pemisahan-engine-dan-uiux.md`. Log keputusan: `docs/architecture/keputusan.md`.
