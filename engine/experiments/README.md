# Eksperimen akurasi engine

Eksperimen kecil yang bisa diulang di CPU (tanpa GPU) untuk menguji klaim akurasi pada data Bahasa Indonesia. Hasil & interpretasi ada di `docs/engine/02-hasil-eksperimen.md`.

| Skrip | Mengukur | Data (lisensi) |
|---|---|---|
| `asr_wer.py` | WER ASR (faster-whisper / Qwen3-ASR) pada audio bersih vs simulasi mic jauh | FLEURS `id_id` test (CC BY 4.0) |
| `speaker_id.py` | Akurasi identifikasi voiceprint vs durasi segmen, kondisi mic, roster tertutup + orang asing, mode cluster | LibriVox-Indonesia, label pembaca (lisensi CC, rekaman domain publik) |
| `conversation_stats.py` | Statistik giliran bicara percakapan nyata + atribusi pada mono mix | DataHive Indonesian Conversations sample (CC BY 4.0) |
| `codeswitch_probe.py` | Probe kualitatif: bagaimana ASR menulis kata Inggris di ucapan Indonesia (bahasa dipaksa vs otomatis, Whisper vs Qwen) | DataHive subset percakapan dari Indonesia |
| `pipeline_e2e_datahive.py` | Smoke test engine end-to-end dengan model lokal (Whisper + WeSpeaker) lewat API, akurasi nama vs channel | DataHive asal Indonesia |
| `common.py` | Simulasi far-field (RIR sintetis + noise), normalisasi teks, embedder WeSpeaker ONNX | — |

## Menjalankan

```bash
python3 -m venv .venv
.venv/bin/pip install faster-whisper jiwer onnxruntime kaldi-native-fbank soundfile numpy scipy pyarrow "av<16"
```

Data diunduh dari HuggingFace:
- `google/fleurs` parquet `id_id/test`
- `indonesian-nlp/librivox-indonesia` (`audio_train.tgz`, `metadata_train.csv.gz`)
- `datahiveai/indonesian-conversations-sample` (`preview/*.mp3`)
- Model `Wespeaker/wespeaker-voxceleb-resnet34-LM` (`voxceleb_resnet34_LM.onnx`)

```bash
python -I asr_wer.py --parquet id_test.parquet --model large-v3-turbo --n 40 --out results/asr_turbo.json
```

```bash
python -I speaker_id.py --exclude 2792 --meta metadata_train.csv.gz --audio-root librivox/ --onnx voxceleb_resnet34_LM.onnx --out results/spk.json
```

```bash
python -I conversation_stats.py --audio-dir datahive/ --onnx voxceleb_resnet34_LM.onnx --out results/conv.json
```

Catatan:
- `faster-whisper` 1.2.1 butuh `av<16`.
- Pembaca LibriVox `2792` dan `3232` kemiripan suaranya 0.94 (kemungkinan orang yang sama), jadi `2792` di-exclude.
- Qwen3-ASR butuh `pip install qwen-asr` (menarik torch + transformers) lalu `--backend qwen`.
- **DataHive "Indonesian" sample tercampur:** metadata negara menunjukkan 4 percakapan dari Filipina (bahasa Tagalog) dan 1 dari Nigeria. Hanya `id_000003/4/6/8/9/10` (negara ID) yang dipakai untuk angka Bahasa Indonesia (`conversation_id.json`, `codeswitch_probe_id.json`). `conversation.json` dan `codeswitch_probe_mixed.json` = semua 11 percakapan (tercampur), disimpan sebagai jejak.

Hasil mentah (JSON) dari run 30 Nov 2026 ada di `results/`. `speaker_id.json` = run pertama dengan pembaca duplikat. `speaker_id_v2.json` = run final (`--exclude 2792`). Teks referensi FLEURS © Google, CC BY 4.0.
