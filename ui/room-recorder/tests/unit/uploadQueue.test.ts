import { afterEach, describe, expect, it, vi } from "vitest";
import { UploadQueue } from "../../src/recorder/uploadQueue";
import type { ChunkStoreLike } from "../../src/recorder/chunkStore";

class MemStore implements ChunkStoreLike {
  m = new Map<string, Blob>();
  async put(r: string, s: number, b: Blob) { this.m.set(`${r}#${s}`, b); }
  async pending() { return [...this.m.keys()].map((k) => { const [recordingId, seq] = k.split("#"); return { recordingId: recordingId!, seq: Number(seq) }; }).sort((a, b) => a.seq - b.seq); }
  async take(r: string, s: number) { return this.m.get(`${r}#${s}`)!; }
  async remove(r: string, s: number) { this.m.delete(`${r}#${s}`); }
}

afterEach(() => vi.useRealTimers());

describe("UploadQueue", () => {
  it("mengunggah berurutan lalu menghapus dari perangkat", async () => {
    const store = new MemStore();
    for (const i of [2, 0, 1]) await store.put("r1", i, new Blob([`c${i}`]));
    const sent: number[] = [];
    const q = new UploadQueue({ uploadChunk: async (_r, seq) => { sent.push(seq); } }, store);
    await q.kick();
    expect(sent).toEqual([0, 1, 2]);
    expect(store.m.size).toBe(0);
    expect(q.status.pending).toBe(0);
  });

  it("gagal → backoff eksponensial + jitter, potongan TIDAK hilang, lanjut otomatis", async () => {
    vi.useFakeTimers();
    const store = new MemStore();
    await store.put("r1", 0, new Blob(["x"]));
    let fail = 2;
    const q = new UploadQueue({ uploadChunk: async () => { if (fail-- > 0) throw new Error("offline"); } }, store, { baseDelayMs: 1000, random: () => 0 });
    await q.kick();
    expect(q.status.failures).toBe(1);
    expect(store.m.size).toBe(1); // masih tersimpan
    await vi.advanceTimersByTimeAsync(500); // backoff #1 = 1000/2 (jitter 0)
    expect(q.status.failures).toBe(2);
    await vi.advanceTimersByTimeAsync(1000); // backoff #2 = 2000/2
    expect(q.status.failures).toBe(0);
    expect(store.m.size).toBe(0);
    q.dispose();
  });

  it("backoff dibatasi maxDelayMs", () => {
    const q = new UploadQueue({ uploadChunk: async () => undefined }, new MemStore(), { baseDelayMs: 1000, maxDelayMs: 30_000, random: () => 1 });
    expect(q.backoffMs(1)).toBe(1000);
    expect(q.backoffMs(4)).toBe(8000);
    expect(q.backoffMs(20)).toBe(30_000);
  });

  it("waitIdle selesai setelah antrean kosong", async () => {
    const store = new MemStore();
    await store.put("r1", 0, new Blob(["x"]));
    const q = new UploadQueue({ uploadChunk: async () => undefined }, store);
    const idle = q.waitIdle();
    await q.kick();
    await expect(idle).resolves.toBeUndefined();
  });
});
