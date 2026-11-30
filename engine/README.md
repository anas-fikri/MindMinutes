# engine/ — Layanan headless MindMinutes

Pipeline: capture → VAD → diarization → identifikasi per cluster (closed-roster, consent-gated) → ASR per segmen → LLM (koreksi glosarium, MoM) → store. Ditambah policy/consent engine, vault biometrik, dan audit log.

Target: **self-hosted, open-source, tanpa biaya berulang**. Stack kandidat (lisensi sudah dicek di HuggingFace, Nov 2026):

| Fungsi | Kandidat | Lisensi | Catatan |
|---|---|---|---|
| ASR (utama) | **Qwen3-ASR-1.7B** | Apache-2.0 | Diuji: WER 4.9% bersih / **7.7% mic jauh**, RTF 0.6 CPU. Forced aligner-nya **tidak** mendukung Indonesia, jadi ASR dijalankan per segmen hasil diarization. |
| ASR (cepat/cadangan) | Whisper large-v3-turbo (faster-whisper) | MIT | Diuji: WER 4.8% bersih / 12.6% mic jauh, RTF 0.3 CPU, timestamp kata bawaan |
| Diarization | pyannote community-1 | CC BY 4.0 (gated, gratis, perlu akun HF) | Atribusi wajib |
| Diarization | NVIDIA Nemotron 3 Diarization | OpenMDW-1.1 (komersial OK) | Maks. 8 pembicara, butuh GPU NVIDIA |
| Diarization | ~~DiariZen~~ | **CC BY-NC 4.0** | **Non-komersial**, hindari untuk produksi |
| Speaker embedding | WeSpeaker ResNet34-LM | CC BY 4.0 | Diuji di `experiments/` |
| LLM (MoM) | Qwen3-8B / 14B | Apache-2.0 | Self-host via llama.cpp / vLLM |
| LLM (Indonesia) | SEA-LION v3 9B IT / Sahabat-AI | MIT / Gemma / Llama 3.1 | Alternatif berbahasa Indonesia |

Kontrak ke UI: `docs/architecture/00-pemisahan-engine-dan-uiux.md`.
