"""Experiment D (qualitative): how ASR renders English words inside Indonesian speech.

No public Indonesian-English code-switched speech corpus with transcripts was found (Nov 2026),
so this is a probe, not a WER benchmark:
  stage "select"  (faster-whisper venv): VAD segments from DataHive conversations (one speaker per
                   channel), transcribe with Whisper language=id, keep segments containing English tokens.
  stage "whisper" : re-transcribe selected segments with Whisper language=None (auto).
  stage "qwen"    (qwen-asr venv): transcribe selected segments with Qwen3-ASR language=Indonesian and None.
Output: one JSON with all hypotheses side by side + counts of English tokens per configuration.

Usage:
  python codeswitch_probe.py select  --audio-dir datahive --out cs.json
  python codeswitch_probe.py whisper --audio-dir datahive --out cs.json
  python codeswitch_probe.py qwen    --audio-dir datahive --out cs.json
"""
from __future__ import annotations

import argparse, glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

SR = 16000
# Common English function words + workplace/logistics terms frequently code-switched in Indonesian offices.
# Words that are also ordinary Indonesian words (data, sistem/system, i) are excluded to avoid false hits.
EN_WORDS = set("""
the and but so because anyway basically actually literally honestly seriously maybe sorry thanks thank you
please okay ok yes yeah no not really very much what why how when where who which that this these those
is are was were be been have has had do does did can could will would should must just only also even
still already again about from with without for into onto over under after before between during
you we they he she it my your our their me him her us them mine
meeting deadline follow up update report review target timeline schedule plan planning project progress
budget cost price invoice payment customer client vendor delivery pickup shipment tracking warehouse stock
order issue problem solution feedback approve approval submit request handle check confirm
team leader manager staff training online offline email chat call share screen link file
kpi sla eta pod cod awb hub linehaul manifest dashboard weekly monthly daily overtime
""".split())
TOKEN = re.compile(r"[a-zA-Z']+")


def en_tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t in EN_WORDS]


def load_segments(audio_dir: str, max_segments: int, seed: int):
    from faster_whisper.audio import decode_audio
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    rng = np.random.default_rng(seed)
    cand = []
    for path in sorted(glob.glob(os.path.join(audio_dir, "*.mp3"))):
        L, R = decode_audio(path, sampling_rate=SR, split_stereo=True)
        for ch, x in (("L", L), ("R", R)):
            opts = VadOptions(min_silence_duration_ms=500, speech_pad_ms=100, min_speech_duration_ms=250)
            for s in get_speech_timestamps(x, opts):
                d = (s["end"] - s["start"]) / SR
                if 2.0 <= d <= 12.0:
                    cand.append((os.path.basename(path), ch, int(s["start"]), int(s["end"])))
    idx = rng.choice(len(cand), size=min(max_segments, len(cand)), replace=False)
    return [cand[i] for i in sorted(idx)]


def _decode_stereo(path):
    try:
        from faster_whisper.audio import decode_audio
        return decode_audio(path, sampling_rate=SR, split_stereo=True)
    except ImportError:  # qwen venv: no faster-whisper, use librosa
        import librosa
        y, _ = librosa.load(path, sr=SR, mono=False)
        return y[0].astype(np.float32), y[1].astype(np.float32)


def cut(audio_dir, f, ch, s, e, cache={}):
    if f not in cache:
        cache.clear()
        cache[f] = _decode_stereo(os.path.join(audio_dir, f))
    L, R = cache[f]
    return (L if ch == "L" else R)[s:e]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["select", "whisper", "qwen"])
    ap.add_argument("--audio-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-segments", type=int, default=160)
    ap.add_argument("--keep", type=int, default=30)
    ap.add_argument("--seed", type=int, default=3)
    a = ap.parse_args()

    if a.stage == "select":
        from faster_whisper import WhisperModel
        m = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8", cpu_threads=4)
        segs = load_segments(a.audio_dir, a.max_segments, a.seed)
        rows = []
        for f, ch, s, e in segs:
            x = cut(a.audio_dir, f, ch, s, e)
            out, _ = m.transcribe(x, language="id", beam_size=5, vad_filter=False, condition_on_previous_text=False)
            hyp = " ".join(o.text for o in out).strip()
            rows.append({"file": f, "ch": ch, "start": s, "end": e, "whisper_id": hyp, "en_whisper_id": en_tokens(hyp)})
        picked = sorted(rows, key=lambda r: -len(r["en_whisper_id"]))[: a.keep]
        picked = [r for r in picked if r["en_whisper_id"]]
        json.dump({"scanned": len(rows), "with_english": sum(1 for r in rows if r["en_whisper_id"]),
                   "segments": picked}, open(a.out, "w"), ensure_ascii=False, indent=1)
        print(f"scanned {len(rows)} segments, {sum(1 for r in rows if r['en_whisper_id'])} contain English tokens; kept {len(picked)}")
        return

    d = json.load(open(a.out))
    if a.stage == "whisper":
        from faster_whisper import WhisperModel
        m = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8", cpu_threads=4)
        for r in d["segments"]:
            x = cut(a.audio_dir, r["file"], r["ch"], r["start"], r["end"])
            out, info = m.transcribe(x, language=None, beam_size=5, vad_filter=False, condition_on_previous_text=False)
            r["whisper_auto"] = " ".join(o.text for o in out).strip()
            r["whisper_auto_lang"] = info.language
            r["en_whisper_auto"] = en_tokens(r["whisper_auto"])
    else:
        import torch
        from qwen_asr import Qwen3ASRModel
        torch.set_num_threads(4)
        m = Qwen3ASRModel.from_pretrained("Qwen/Qwen3-ASR-1.7B", dtype=torch.float32, device_map="cpu",
                                          max_inference_batch_size=1, max_new_tokens=256)
        for r in d["segments"]:
            x = cut(a.audio_dir, r["file"], r["ch"], r["start"], r["end"])
            r["qwen_id"] = m.transcribe(audio=(x, SR), language="Indonesian")[0].text
            res = m.transcribe(audio=(x, SR), language=None)[0]
            r["qwen_auto"], r["qwen_auto_lang"] = res.text, res.language
            r["en_qwen_id"], r["en_qwen_auto"] = en_tokens(r["qwen_id"]), en_tokens(r["qwen_auto"])
    json.dump(d, open(a.out, "w"), ensure_ascii=False, indent=1)
    print("done", a.stage)


if __name__ == "__main__":
    main()
