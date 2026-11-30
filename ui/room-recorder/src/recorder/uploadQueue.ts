import type { EngineClient } from "../engine/types";
import type { ChunkStoreLike } from "./chunkStore";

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
 * Mengunggah potongan terenkripsi secara berurutan ke Engine.
 * Gagal → exponential backoff + jitter (tidak membanjiri server saat jaringan pulih).
 * Berhasil → potongan dihapus dari perangkat.
 */
export class UploadQueue {
  private running = false;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private idleWaiters: Array<() => void> = [];
  status: UploadStatus = { pending: 0, uploading: false, failures: 0, lastError: null, nextRetryAt: null };

  constructor(
    private readonly engine: Pick<EngineClient, "uploadChunk">,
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
    if (this.running) return;
    if (this.timer) { clearTimeout(this.timer); this.timer = null; }
    this.running = true;
    this.set({ uploading: true, nextRetryAt: null });
    try {
      for (;;) {
        const pending = await this.store.pending();
        this.set({ pending: pending.length });
        const next = pending[0];
        if (!next) break;
        const blob = await this.store.take(next.recordingId, next.seq);
        await this.engine.uploadChunk(next.recordingId, next.seq, blob);
        await this.store.remove(next.recordingId, next.seq);
        this.set({ failures: 0, lastError: null });
      }
      this.set({ uploading: false, pending: 0 });
      this.idleWaiters.splice(0).forEach((r) => r());
    } catch (e) {
      const failures = this.status.failures + 1;
      const delay = this.backoffMs(failures);
      this.set({ uploading: false, failures, lastError: e instanceof Error ? e.message : String(e), nextRetryAt: Date.now() + delay });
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
