/**
 * Meter kualitas audio, logika DSP murni (kelas L, D-006: tanpa AI). Dipakai bersama oleh perekam ruang rapat
 * dan wizard sidik suara di aplikasi web (satu sumber: ui/shared/audio/quality.ts).
 * Ambang di bawah adalah titik awal, kalibrasi dengan rekaman ruang rapat nyata saat PoC.
 */
export type QualityIssue = "ok" | "silent" | "too_quiet" | "clipping" | "noisy";

export interface FrameStats { rms: number; peak: number; clipRatio: number }
export interface QualityReport { issue: QualityIssue; levelDb: number; noiseFloorDb: number; clipRatio: number }

export const THRESHOLDS = {
  /** Di bawah ini dianggap hening (tidak ada yang bicara). */
  silentDb: -60,
  /** Level bicara (persentil 90) di bawah ini → "terdengar jauh". */
  quietDb: -42,
  /** Porsi sampel |x| ≥ 0.99 di atas ini → clipping. */
  clipRatio: 0.01,
  /** Noise floor (persentil 10) di atas ini dan selisih bicara–noise < snrDb → "bising". */
  noisyFloorDb: -45,
  snrDb: 12,
};

export const toDbfs = (x: number): number => 20 * Math.log10(Math.max(x, 1e-9));

export function frameStats(samples: Float32Array): FrameStats {
  let sum = 0, peak = 0, clipped = 0;
  for (let i = 0; i < samples.length; i++) {
    const v = Math.abs(samples[i] ?? 0);
    sum += v * v;
    if (v > peak) peak = v;
    if (v >= 0.99) clipped++;
  }
  const n = Math.max(samples.length, 1);
  return { rms: Math.sqrt(sum / n), peak, clipRatio: clipped / n };
}

function percentile(sorted: number[], p: number): number {
  if (!sorted.length) return -Infinity;
  const idx = Math.min(sorted.length - 1, Math.max(0, Math.round((p / 100) * (sorted.length - 1))));
  return sorted[idx] ?? -Infinity;
}

/** Jendela bergulir statistik frame (default 12 frame × 250 ms ≈ 3 detik). */
export class QualityTracker {
  private frames: FrameStats[] = [];
  constructor(private readonly windowSize = 12) {}

  push(f: FrameStats): void {
    this.frames.push(f);
    if (this.frames.length > this.windowSize) this.frames.shift();
  }

  evaluate(): QualityReport {
    const dbs = this.frames.map((f) => toDbfs(f.rms)).sort((a, b) => a - b);
    const levelDb = percentile(dbs, 90);
    const noiseFloorDb = percentile(dbs, 10);
    const clipRatio = this.frames.reduce((a, f) => a + f.clipRatio, 0) / Math.max(this.frames.length, 1);
    let issue: QualityIssue = "ok";
    if (clipRatio > THRESHOLDS.clipRatio) issue = "clipping";
    else if (levelDb < THRESHOLDS.silentDb) issue = "silent";
    else if (levelDb < THRESHOLDS.quietDb) issue = "too_quiet";
    else if (noiseFloorDb > THRESHOLDS.noisyFloorDb && levelDb - noiseFloorDb < THRESHOLDS.snrDb) issue = "noisy";
    return { issue, levelDb, noiseFloorDb, clipRatio };
  }
}

/** Tampilkan masalah hanya bila muncul ≥ `need` evaluasi berturut-turut (cegah kedip). */
export function debounceIssue(history: QualityIssue[], need = 2): QualityIssue {
  const last = history.slice(-need);
  if (last.length < need) return "ok";
  const first = last[0]!;
  return last.every((x) => x === first) && first !== "silent" ? first : "ok";
}
