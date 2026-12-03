import { afterEach, describe, expect, it, vi } from "vitest";
import { UploadQueue, resumeSeq } from "../../src/recorder/uploadQueue";
import type { ChunkStoreLike, FinishIntent } from "../../src/recorder/chunkStore";
import { EngineError } from "../../src/engine/http";

class MemStore implements ChunkStoreLike {
  m = new Map<string, Blob>();
  async put(r: string, s: number, b: Blob) { this.m.set(`${r}#${s}`, b); }
  async pending() { return [...this.m.keys()].map((k) => { const [recordingId, seq] = k.split("#"); return { recordingId: recordingId!, seq: Number(seq) }; }).sort((a, b) => a.seq - b.seq); }
  async take(r: string, s: number) { return this.m.get(`${r}#${s}`)!; }
  async remove(r: string, s: number) { this.m.delete(`${r}#${s}`); }
  f = new Map<string, number>();
  async markFinished(r: string, total: number) { this.f.set(r, total); }
  async finishes(): Promise<FinishIntent[]> { return [...this.f].map(([recordingId, totalChunks]) => ({ recordingId, totalChunks })); }
  async clearFinished(r: string) { this.f.delete(r); }
}

const noFinish = { finishRecording: async () => undefined };

afterEach(() => vi.useRealTimers());

describe("UploadQueue", () => {
  it("mengunggah berurutan lalu menghapus dari perangkat", async () => {
    const store = new MemStore();
    for (const i of [2, 0, 1]) await store.put("r1", i, new Blob([`c${i}`]));
    const sent: number[] = [];
    const q = new UploadQueue({ ...noFinish, uploadChunk: async (_r, seq) => { sent.push(seq); } }, store);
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
    const q = new UploadQueue({ ...noFinish, uploadChunk: async () => { if (fail-- > 0) throw new Error("offline"); } }, store, { baseDelayMs: 1000, random: () => 0 });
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
    const q = new UploadQueue({ ...noFinish, uploadChunk: async () => undefined }, new MemStore(), { baseDelayMs: 1000, maxDelayMs: 30_000, random: () => 1 });
    expect(q.backoffMs(1)).toBe(1000);
    expect(q.backoffMs(4)).toBe(8000);
    expect(q.backoffMs(20)).toBe(30_000);
  });

  it("waitIdle selesai setelah antrean kosong", async () => {
    const store = new MemStore();
    await store.put("r1", 0, new Blob(["x"]));
    const q = new UploadQueue({ ...noFinish, uploadChunk: async () => undefined }, store);
    const idle = q.waitIdle();
    await q.kick();
    await expect(idle).resolves.toBeUndefined();
  });

  it("niat selesai dikirim SETELAH semua potongan rekaman itu terunggah, lalu dihapus", async () => {
    const store = new MemStore();
    const log: string[] = [];
    await store.put("r1", 0, new Blob(["a"]));
    await store.put("r1", 1, new Blob(["b"]));
    await store.markFinished("r1", 2);
    const q = new UploadQueue({ uploadChunk: async (_r, seq) => { log.push(`chunk${seq}`); }, finishRecording: async (r, n) => { log.push(`finish:${r}:${n}`); } }, store);
    await q.kick();
    expect(log).toEqual(["chunk0", "chunk1", "finish:r1:2"]);
    expect(store.f.size).toBe(0);
    expect(q.status.pending).toBe(0);
  });

  it("finish gagal (engine mati) → tetap tersimpan, dicoba ulang dengan backoff", async () => {
    vi.useFakeTimers();
    const store = new MemStore();
    await store.markFinished("r1", 3);
    let fail = 1;
    const sent: string[] = [];
    const q = new UploadQueue({ uploadChunk: async () => undefined, finishRecording: async (r) => { if (fail-- > 0) throw new Error("offline"); sent.push(r); } },
      store, { baseDelayMs: 1000, random: () => 0 });
    await q.kick();
    expect(q.status.failures).toBe(1);
    expect(q.status.pending).toBe(1); // niat selesai ikut dihitung: layar tidak bilang "semua terkirim"
    expect(store.f.size).toBe(1);
    await vi.advanceTimersByTimeAsync(500);
    expect(sent).toEqual(["r1"]);
    expect(store.f.size).toBe(0);
    q.dispose();
  });

  it("tahan reload: antrean baru dengan store yang sama mengirim niat selesai yang tertinggal", async () => {
    const store = new MemStore();
    await store.put("r1", 0, new Blob(["a"]));
    await store.markFinished("r1", 1);
    const sent: string[] = [];
    await new UploadQueue({ uploadChunk: async () => undefined, finishRecording: async (r) => { sent.push(r); } }, store).kick();
    expect(sent).toEqual(["r1"]);
  });

  it("finish ditolak 409 (status/total lain) → dibuang, tidak diulang selamanya", async () => {
    const store = new MemStore();
    await store.markFinished("r1", 2);
    let calls = 0;
    const q = new UploadQueue({ uploadChunk: async () => undefined, finishRecording: async () => { calls++; throw new EngineError(409, "rekaman berstatus processed"); } }, store);
    await q.kick();
    expect(calls).toBe(1);
    expect(store.f.size).toBe(0);
    expect(q.status.failures).toBe(0);
    expect(q.status.lastError).toContain("409");
  });
});

describe("resumeSeq", () => {
  it("melanjutkan setelah potongan tertinggi di server ATAU di perangkat (belum terunggah)", () => {
    expect(resumeSeq(0, [], "r1")).toBe(0);
    expect(resumeSeq(3, [{ recordingId: "r1", seq: 1 }], "r1")).toBe(3);
    expect(resumeSeq(3, [{ recordingId: "r1", seq: 5 }, { recordingId: "r2", seq: 9 }], "r1")).toBe(6);
  });
});

const httpErr = (status: number) => Object.assign(new Error(`HTTP ${status}`), { status });

describe("UploadQueue: penolakan permanen tidak menahan antrean", () => {
  it("potongan ditolak 409 (rekaman sudah diselesaikan admin) dibuang, rekaman berikutnya tetap terkirim", async () => {
    const store = new MemStore();
    await store.put("lama", 0, new Blob(["x"]));
    await store.put("baru", 1, new Blob(["y"]));
    await store.markFinished("baru", 2);
    const sent: string[] = [], finished: string[] = [];
    const q = new UploadQueue({
      uploadChunk: async (r) => { if (r === "lama") throw httpErr(409); sent.push(r); },
      finishRecording: async (r) => { finished.push(r); },
    }, store);
    await q.kick();
    expect(sent).toEqual(["baru"]);
    expect(finished).toEqual(["baru"]);
    expect(store.m.size).toBe(0);
    expect(q.status.failures).toBe(0);
  });

  it("niat selesai ditolak 404 dibuang, niat rekaman lain tetap terkirim", async () => {
    const store = new MemStore();
    await store.markFinished("a", 1);
    await store.markFinished("b", 1);
    const finished: string[] = [];
    const q = new UploadQueue({
      uploadChunk: async () => undefined,
      finishRecording: async (r) => { if (r === "a") throw httpErr(404); finished.push(r); },
    }, store);
    await q.kick();
    expect(finished).toEqual(["b"]);
    expect(store.f.size).toBe(0);
  });

  it.each([401, 403])("%i (token dicabut / perangkat dipasangkan ulang): potongan dan niat TIDAK dibuang", async (status) => {
    vi.useFakeTimers();
    const store = new MemStore();
    await store.put("r", 0, new Blob(["x"]));
    await store.markFinished("r", 1);
    const q = new UploadQueue({ uploadChunk: async () => { throw httpErr(status); }, finishRecording: async () => { throw httpErr(status); } },
      store, { random: () => 0 });
    await q.kick();
    expect(store.m.size).toBe(1);
    expect(store.f.size).toBe(1);
    expect(q.status.failures).toBe(1);
    q.dispose();
  });

  it("503 bukan penolakan permanen: niat tetap disimpan dan dicoba lagi", async () => {
    vi.useFakeTimers();
    const store = new MemStore();
    await store.markFinished("a", 1);
    const q = new UploadQueue({ uploadChunk: async () => undefined, finishRecording: async () => { throw httpErr(503); } }, store,
      { random: () => 0 });
    await q.kick();
    expect(store.f.size).toBe(1);
    expect(q.status.failures).toBe(1);
    q.dispose();
  });

  it("potongan + niat selesai tertulis saat loop sedang membaca: finish tidak mendahului potongan, tidak ada yang tertinggal", async () => {
    const store = new MemStore();
    const origPending = store.pending.bind(store);
    let q!: UploadQueue;
    let once = true;
    store.pending = async () => {
      const r = await origPending();
      if (once) { // perekam menyimpan potongan terakhir dan niat selesai tepat setelah antrean membaca
        once = false;
        await store.put("r", 0, new Blob(["z"]));
        await store.markFinished("r", 1);
        void q.kick();
      }
      return r;
    };
    const order: string[] = [];
    q = new UploadQueue({
      uploadChunk: async (_r, s) => { order.push(`chunk${s}`); },
      finishRecording: async () => { order.push("finish"); },
    }, store);
    await q.kick();
    expect(order).toEqual(["chunk0", "finish"]);
    expect(store.m.size + store.f.size).toBe(0);
  });

  it("403 (rekaman ruang lama setelah dipasangkan ulang) tidak menahan rekaman ruang baru; data ruang lama tetap disimpan", async () => {
    vi.useFakeTimers();
    const store = new MemStore();
    await store.put("ruangA", 0, new Blob(["a"]));
    await store.markFinished("ruangA", 1);
    await store.put("ruangB", 0, new Blob(["b"]));
    await store.markFinished("ruangB", 1);
    const sent: string[] = [], finished: string[] = [];
    const q = new UploadQueue({
      uploadChunk: async (r) => { if (r === "ruangA") throw httpErr(403); sent.push(r); },
      finishRecording: async (r) => { finished.push(r); },
    }, store, { random: () => 0 });
    await q.kick();
    expect(sent).toEqual(["ruangB"]);
    expect(finished).toEqual(["ruangB"]); // niat ruang A tidak terkirim: potongannya belum di server
    expect([...store.m.keys()]).toEqual(["ruangA#0"]);
    expect([...store.f.keys()]).toEqual(["ruangA"]);
    expect(q.status.failures).toBe(1); // dicoba lagi lewat backoff
    q.dispose();
  });
});
