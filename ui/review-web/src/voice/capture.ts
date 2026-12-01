import { QualityTracker, frameStats, type QualityReport } from "../../../shared/audio/quality";

/**
 * Mikrofon untuk wizard sidik suara. Constraint SAMA dengan perekam ruang rapat (tanpa echo cancellation, noise
 * suppression, AGC) supaya sidik suara dibuat dari sinyal yang mirip dengan rekaman rapat yang nanti dicocokkan.
 * Audio hanya dikirim sekali ke engine (diproses di memori lalu dibuang); tidak disimpan di browser.
 */
export const AUDIO_CONSTRAINTS: MediaTrackConstraints = { channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false };

export type MicError = "unsupported" | "denied" | "no_device" | "failed";

export function micErrorOf(e: unknown): MicError {
  const name = e instanceof DOMException ? e.name : "";
  if (name === "NotAllowedError" || name === "SecurityError") return "denied";
  if (name === "NotFoundError" || name === "OverconstrainedError") return "no_device";
  return "failed";
}

function pickMimeType(): string | undefined {
  const types = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/webm"];
  return typeof MediaRecorder !== "undefined" ? types.find((t) => MediaRecorder.isTypeSupported(t)) : undefined;
}

export interface Mic {
  stream: MediaStream;
  /** Laporan kualitas jendela ~3 dtk terakhir (DSP murni, tanpa AI). */
  report(): QualityReport;
  /** Level sesaat (dBFS) untuk bar meter. */
  levelDb(): number;
  record(ms: number, onTick?: (elapsedMs: number) => void): Recording;
  close(): void;
}

export interface Recording { done: Promise<Blob>; stop(): void; elapsedMs(): number }

/** Panggil langsung dari handler klik: AudioContext dibuat SEBELUM await pertama supaya masih membawa aktivasi
 *  pengguna (kebijakan autoplay); kalau tidak, context tertahan "suspended" dan meter hanya membaca nol. */
export async function openMic(): Promise<Mic> {
  if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") throw new DOMException("unsupported", "NotSupportedError");
  const ctx = new AudioContext();
  let stream: MediaStream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: AUDIO_CONSTRAINTS });
  } catch (e) {
    void ctx.close();
    throw e;
  }
  if (ctx.state === "suspended") await ctx.resume();
  const src = ctx.createMediaStreamSource(stream);
  const analyser = ctx.createAnalyser();
  analyser.fftSize = 2048;
  src.connect(analyser);
  const buf = new Float32Array(analyser.fftSize);
  const tracker = new QualityTracker(12);
  let last = -120;
  const timer = window.setInterval(() => {
    analyser.getFloatTimeDomainData(buf);
    const f = frameStats(buf);
    tracker.push(f);
    last = 20 * Math.log10(Math.max(f.rms, 1e-9));
  }, 250);

  return {
    stream,
    report: () => tracker.evaluate(),
    levelDb: () => last,
    record(ms, onTick) {
      const mime = pickMimeType();
      const rec = new MediaRecorder(stream, mime ? { mimeType: mime, audioBitsPerSecond: 64_000 } : undefined);
      const parts: BlobPart[] = [];
      const start = performance.now();
      rec.ondataavailable = (e) => { if (e.data.size) parts.push(e.data); };
      const done = new Promise<Blob>((resolve, reject) => {
        rec.onstop = () => resolve(new Blob(parts, { type: rec.mimeType || "audio/webm" }));
        rec.onerror = () => reject(new Error("rekaman gagal"));
      });
      const tick = window.setInterval(() => onTick?.(performance.now() - start), 200);
      const auto = window.setTimeout(() => { if (rec.state !== "inactive") rec.stop(); }, ms);
      void done.finally(() => { clearInterval(tick); clearTimeout(auto); });
      rec.start(1000);
      return { done, stop: () => { if (rec.state !== "inactive") rec.stop(); }, elapsedMs: () => performance.now() - start };
    },
    close() {
      clearInterval(timer);
      stream.getTracks().forEach((t) => t.stop()); // indikator mikrofon browser mati
      void ctx.close();
    },
  };
}
