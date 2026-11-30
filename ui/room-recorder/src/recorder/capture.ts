/**
 * Tangkapan audio ruang rapat via MediaRecorder.
 * Pemrosesan suara browser (AGC/noise suppression/echo cancel) dimatikan: engine ASR & diarization
 * bekerja lebih baik dengan sinyal mentah (lihat docs/engine/01 & 02). Bisa diubah per perangkat.
 */
export const AUDIO_CONSTRAINTS: MediaTrackConstraints = {
  channelCount: 1,
  echoCancellation: false,
  noiseSuppression: false,
  autoGainControl: false,
};

export const CHUNK_MS = 5000;

export function pickMimeType(): string | undefined {
  if (typeof MediaRecorder === "undefined") return undefined;
  return ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/webm", "audio/mp4"].find((t) => MediaRecorder.isTypeSupported(t));
}

export interface CaptureSession {
  analyser: AnalyserNode;
  pause(): void;
  resume(): void;
  /** Hentikan & tunggu potongan terakhir. */
  stop(): Promise<void>;
}

export async function startCapture(onChunk: (seq: number, blob: Blob) => void): Promise<CaptureSession> {
  if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
    throw new Error("unsupported");
  }
  const stream = await navigator.mediaDevices.getUserMedia({ audio: AUDIO_CONSTRAINTS });
  const mimeType = pickMimeType();
  const recorder = new MediaRecorder(stream, mimeType ? { mimeType, audioBitsPerSecond: 64_000 } : undefined);
  const ctx = new AudioContext();
  const analyser = ctx.createAnalyser();
  analyser.fftSize = 2048;
  ctx.createMediaStreamSource(stream).connect(analyser);

  let seq = 0;
  recorder.ondataavailable = (e) => {
    if (e.data && e.data.size > 0) onChunk(seq++, e.data);
  };
  recorder.start(CHUNK_MS);

  return {
    analyser,
    pause: () => { if (recorder.state === "recording") recorder.pause(); },
    resume: () => { if (recorder.state === "paused") recorder.resume(); },
    stop: () =>
      new Promise<void>((resolve) => {
        const done = () => {
          stream.getTracks().forEach((t) => t.stop());
          void ctx.close();
          resolve();
        };
        if (recorder.state === "inactive") return done();
        recorder.addEventListener("stop", done, { once: true });
        recorder.stop();
      }),
  };
}

/** Rekam klip pendek (persetujuan lisan, ±10 detik) sebagai bukti terpisah dari rekaman rapat. */
export async function recordClip(ms: number, onTick?: (remainingMs: number) => void): Promise<Blob> {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: AUDIO_CONSTRAINTS });
  const mimeType = pickMimeType();
  const rec = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
  const parts: Blob[] = [];
  rec.ondataavailable = (e) => { if (e.data.size) parts.push(e.data); };
  const started = Date.now();
  const tick = setInterval(() => onTick?.(Math.max(0, ms - (Date.now() - started))), 200);
  return new Promise((resolve) => {
    rec.onstop = () => {
      clearInterval(tick);
      stream.getTracks().forEach((t) => t.stop());
      resolve(new Blob(parts, { type: rec.mimeType || "audio/webm" }));
    };
    rec.start();
    setTimeout(() => rec.stop(), ms);
  });
}
