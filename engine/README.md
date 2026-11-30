# engine/ — Layanan headless MindMinutes

Pipeline: capture → VAD → ASR → diarization → identifikasi (closed-roster, consent-gated) → LLM (koreksi glosarium, MoM) → store. Ditambah policy/consent engine, vault biometrik, dan audit log.

Target: **self-hosted, open-source, tanpa biaya berulang**. Stack kandidat (lisensi sudah dicek di HuggingFace, Nov 2026):

| Fungsi | Kandidat | Lisensi | Catatan |
|---|---|---|---|
| ASR | Whisper large-v3 / large-v3-turbo (faster-whisper) | Apache-2.0 / MIT | Diuji di `experiments/` |
| ASR | Qwen3-ASR-1.7B | Apache-2.0 | Mendukung Bahasa Indonesia |
| Diarization | pyannote community-1 | CC BY 4.0 (gated, gratis, perlu akun HF) | Atribusi wajib |
| Diarization | NVIDIA Nemotron 3 Diarization | OpenMDW-1.1 (komersial OK) | Maks. 8 pembicara, butuh GPU NVIDIA |
| Diarization | ~~DiariZen~~ | **CC BY-NC 4.0** | **Non-komersial**, hindari untuk produksi |
| Speaker embedding | WeSpeaker ResNet34-LM | CC BY 4.0 | Diuji di `experiments/` |
| LLM (MoM) | Qwen3-8B / 14B | Apache-2.0 | Self-host via llama.cpp / vLLM |
| LLM (Indonesia) | SEA-LION v3 9B IT / Sahabat-AI | MIT / Gemma / Llama 3.1 | Alternatif berbahasa Indonesia |

Kontrak ke UI: `docs/architecture/00-pemisahan-engine-dan-uiux.md`.
