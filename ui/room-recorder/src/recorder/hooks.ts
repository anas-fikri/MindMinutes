import { useEffect, useRef, useState } from "react";
import { QualityTracker, debounceIssue, frameStats, type QualityIssue } from "./quality";

/** Analisis kualitas audio tiap 250 ms, keputusan tiap 1 detik dengan debounce. */
export function useAudioQuality(analyser: AnalyserNode | null, active: boolean): QualityIssue {
  const [issue, setIssue] = useState<QualityIssue>("ok");
  useEffect(() => {
    if (!analyser || !active) { setIssue("ok"); return; }
    const tracker = new QualityTracker(12);
    const buf = new Float32Array(analyser.fftSize);
    const history: QualityIssue[] = [];
    let n = 0;
    const id = setInterval(() => {
      analyser.getFloatTimeDomainData(buf);
      tracker.push(frameStats(buf));
      if (++n % 4 === 0) {
        history.push(tracker.evaluate().issue);
        if (history.length > 5) history.shift();
        setIssue(debounceIssue(history, 2));
      }
    }, 250);
    return () => clearInterval(id);
  }, [analyser, active]);
  return issue;
}

/** Layar tetap menyala selama merekam (Screen Wake Lock API). */
export function useWakeLock(active: boolean): void {
  const lock = useRef<WakeLockSentinel | null>(null);
  useEffect(() => {
    if (!active || !("wakeLock" in navigator)) return;
    let cancelled = false;
    const acquire = async () => {
      try {
        const s = await navigator.wakeLock.request("screen");
        if (cancelled) { void s.release(); return; }
        lock.current = s;
      } catch { /* ditolak (mis. baterai lemah): perekaman tetap jalan */ }
    };
    const onVis = () => { if (document.visibilityState === "visible") void acquire(); };
    void acquire();
    document.addEventListener("visibilitychange", onVis);
    return () => {
      cancelled = true;
      document.removeEventListener("visibilitychange", onVis);
      void lock.current?.release();
      lock.current = null;
    };
  }, [active]);
}

/** Jam yang berdetak setiap `ms` saat aktif (untuk timer rekam). */
export function useNow(active: boolean, ms = 500): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!active) return;
    const id = setInterval(() => setNow(Date.now()), ms);
    return () => clearInterval(id);
  }, [active, ms]);
  return now;
}

/** Status jaringan browser. */
export function useOnline(): boolean {
  const [online, setOnline] = useState(() => (typeof navigator === "undefined" ? true : navigator.onLine));
  useEffect(() => {
    const on = () => setOnline(true), off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => { window.removeEventListener("online", on); window.removeEventListener("offline", off); };
  }, []);
  return online;
}

export function formatDuration(ms: number): string {
  const s = Math.floor(ms / 1000);
  const hh = String(Math.floor(s / 3600)).padStart(2, "0");
  const mm = String(Math.floor((s % 3600) / 60)).padStart(2, "0");
  const ss = String(s % 60).padStart(2, "0");
  return `${hh}:${mm}:${ss}`;
}
