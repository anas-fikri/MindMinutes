import { describe, expect, it } from "vitest";
import { QualityTracker, debounceIssue, frameStats, toDbfs } from "../../src/recorder/quality";

const sine = (amp: number, n = 2048) => Float32Array.from({ length: n }, (_, i) => amp * Math.sin((2 * Math.PI * 440 * i) / 16000));
const noise = (amp: number, n = 2048, seed = 1) => {
  let s = seed;
  return Float32Array.from({ length: n }, () => { s = (s * 16807) % 2147483647; return amp * ((s / 2147483647) * 2 - 1); });
};

describe("frameStats", () => {
  it("RMS sinus = amp/√2", () => {
    expect(frameStats(sine(0.5)).rms).toBeCloseTo(0.5 / Math.SQRT2, 2);
    expect(toDbfs(1)).toBe(0);
    expect(toDbfs(0.1)).toBeCloseTo(-20, 5);
  });
  it("mendeteksi clipping", () => {
    expect(frameStats(Float32Array.from({ length: 100 }, (_, i) => (i % 10 === 0 ? 1 : 0.1))).clipRatio).toBeCloseTo(0.1, 5);
  });
});

describe("QualityTracker", () => {
  const run = (frames: Float32Array[]) => { const t = new QualityTracker(12); frames.forEach((f) => t.push(frameStats(f))); return t.evaluate(); };

  it("bicara jelas → ok", () => {
    expect(run([...Array(8)].map(() => sine(0.2)).concat([...Array(4)].map((_, i) => noise(0.002, 2048, i + 1)))).issue).toBe("ok");
  });
  it("suara jauh/pelan → too_quiet", () => {
    expect(run([...Array(12)].map(() => sine(0.008))).issue).toBe("too_quiet");
  });
  it("hening → silent (tidak ditampilkan sebagai masalah)", () => {
    expect(run([...Array(12)].map(() => noise(0.0002))).issue).toBe("silent");
  });
  it("pecah → clipping", () => {
    expect(run([...Array(12)].map(() => sine(1.4).map((x) => Math.max(-1, Math.min(1, x))))).issue).toBe("clipping");
  });
  it("bising stabil (bicara ≈ noise) → noisy", () => {
    expect(run([...Array(12)].map((_, i) => noise(0.05, 2048, i + 3))).issue).toBe("noisy");
  });
});

describe("debounceIssue", () => {
  it("butuh 2 evaluasi berturut-turut yang sama, 'silent' tidak ditampilkan", () => {
    expect(debounceIssue(["ok", "too_quiet"])).toBe("ok");
    expect(debounceIssue(["too_quiet", "too_quiet"])).toBe("too_quiet");
    expect(debounceIssue(["silent", "silent"])).toBe("ok");
  });
});
