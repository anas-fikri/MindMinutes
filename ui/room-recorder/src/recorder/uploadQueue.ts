import type { EngineClient } from "../engine/types";
import type { ChunkRef, ChunkStoreLike } from "./chunkStore";

export interface UploadStatus {
  pending: number;
  uploading: boolean;
  failures: number;
  lastError: string | null;
  nextRetryAt: number | null;
}

export interface UploadQueueOptions {
  baseDelayMs?: number;
  maxDelayMs?: number;
  random?: () => number;
  onChange?: (s: UploadStatus) => void;
}

/**
 * Mengunggah potongan terenkripsi secara berurutan ke Engine, lalu sinyal "rekaman selesai" yang tersimpan.
 * Gagal → exponential backoff + jitter (tidak membanjiri server saat jaringan pulih).
 * Berhasil → potongan / niat selesai dihapus dari perangkat.
 */
export class UploadQueue {
  private running = false;
  private again = false; // kick() saat loop berjalan: periksa ulang sebelum berhenti (data baru bisa tertulis setelah dibaca)
  private timer: ReturnType<typeof setTimeout> | null = null;
  private idleWaiters: Array<() => void> = [];
  status: UploadStatus = { pending: 0, uploading: false, failures: 0, lastError: null, nextRetryAt: null };

  constructor(
    private readonly engine: Pick<EngineClient, "uploadChunk" | "finishRecording">,
    private readonly store: ChunkStoreLike,
    private readonly opts: UploadQueueOptions = {},
  ) {}

  private set(patch: Partial<UploadStatus>) {
    this.status = { ...this.status, ...patch };
    this.opts.onChange?.(this.status);
  }

  backoffMs(failures: number): number {
    const base = this.opts.baseDelayMs ?? 1000, max = this.opts.maxDelayMs ?? 30_000;
    const exp = Math.min(max, base * 2 ** Math.max(0, failures - 1));
    return Math.round(exp / 2 + (this.opts.random ?? Math.random)() * (exp / 2)); // "equal jitter"
  }

  /** Mulai/lanjutkan unggah. Aman dipanggil berulang. */
  async kick(): Promise<void> {
    if (this.running) { this.again = true; return; }
    if (this.timer) { clearTimeout(this.timer); this.timer = null; }
    this.running = true;
    this.again = false;
    this.set({ uploading: true, nextRetryAt: null });
    try {
      // 403 = rekaman milik ruang lain (perangkat dipasangkan ulang): data disimpan, tapi rekaman itu
      // dilewati di putaran ini agar rekaman lain di tablet tetap terunggah; dicoba lagi lewat backoff.
      const blocked = new Map<string, unknown>();
      for (;;) {
        // Niat selesai dibaca SEBELUM potongan: niat ditulis setelah potongan terakhir tersimpan,
        // jadi niat yang terlihat di sini pasti melihat seluruh potongannya di bacaan berikut.
        const finishes = await this.store.finishes();
        const pending = await this.store.pending();
        this.set({ pending: pending.length + finishes.length });
        const next = pending.find((c) => !blocked.has(c.recordingId));
        if (next) {
          try {
            const blob = await this.store.take(next.recordingId, next.seq);
            await this.engine.uploadChunk(next.recordingId, next.seq, blob);
            this.set({ failures: 0, lastError: null });
          } catch (e) {
            if (isOtherRoom(e)) { blocked.set(next.recordingId, e); continue; }
            if (!isFinal(e)) throw e;
            // Ditolak permanen (mis. rekaman sudah diselesaikan admin): buang, jangan menahan rekaman lain di belakangnya.
            this.set({ lastError: errText(e) });
          }
          await this.store.remove(next.recordingId, next.seq);
          continue;
        }
        // Semua potongan rekaman ini sudah di server: baru boleh bilang selesai (engine memproses sesuai totalChunks).
        // Rekaman yang potongannya tertahan 403 ada di `blocked`, jadi niatnya ikut menunggu.
        const fin = finishes.find((f) => !blocked.has(f.recordingId));
        if (!fin) {
          if (blocked.size) throw blocked.values().next().value;
          if (!this.again) break;
          this.again = false;
          continue;
        }
        try {
          await this.engine.finishRecording(fin.recordingId, fin.totalChunks);
          this.set({ failures: 0, lastError: null });
        } catch (e) {
          if (isOtherRoom(e)) { blocked.set(fin.recordingId, e); continue; }
          if (!isFinal(e)) throw e;
          // 409/404: mengulang tidak akan pernah berhasil, dan niat ini tidak boleh menahan niat lain.
          this.set({ lastError: errText(e) });
        }
        await this.store.clearFinished(fin.recordingId);
      }
      this.set({ uploading: false, pending: 0 });
      this.idleWaiters.splice(0).forEach((r) => r());
    } catch (e) {
      const failures = this.status.failures + 1;
      const delay = this.backoffMs(failures);
      this.set({ uploading: false, failures, lastError: errText(e), nextRetryAt: Date.now() + delay });
      this.timer = setTimeout(() => { void this.kick(); }, delay);
    } finally {
      this.running = false;
    }
  }

  /** Resolve saat semua potongan terunggah. */
  waitIdle(): Promise<void> {
    if (!this.running && this.status.pending === 0 && this.status.failures === 0) return Promise.resolve();
    return new Promise((r) => this.idleWaiters.push(r));
  }

  dispose(): void {
    if (this.timer) clearTimeout(this.timer);
  }
}

/** Seq awal saat rekaman aktif dilanjutkan: setelah potongan tertinggi di server maupun yang masih antre di perangkat. */
export function resumeSeq(serverNextSeq: number, pending: ChunkRef[], recordingId: string): number {
  const local = pending.filter((c) => c.recordingId === recordingId).reduce((m, c) => Math.max(m, c.seq + 1), 0);
  return Math.max(serverNextSeq, local);
}

/**
 * Hanya status yang pasti tak akan pernah berhasil: rekaman/rapat tidak ada (404/410), status rekaman lain (409),
 * isi ditolak (413/415/422). 401/403 (token dicabut, perangkat dipasangkan ulang) TIDAK final: audio tetap
 * disimpan sampai perangkat dipasangkan lagi. Jaringan putus/5xx: coba lagi.
 */
const FINAL = new Set([404, 409, 410, 413, 415, 422]);
function isFinal(e: unknown): boolean {
  return FINAL.has((e as { status?: number }).status ?? 0);
}

function isOtherRoom(e: unknown): boolean {
  return (e as { status?: number }).status === 403;
}

function errText(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}
