// @vitest-environment node
import "fake-indexeddb/auto";
import { IDBFactory } from "fake-indexeddb";
import { describe, expect, it } from "vitest";
import { EncryptedChunkStore } from "../../src/recorder/chunkStore";

describe("EncryptedChunkStore", () => {
  it("menyimpan ciphertext (bukan plaintext) dan bisa dibaca kembali utuh", async () => {
    const store = new EncryptedChunkStore();
    const audio = new TextEncoder().encode("RIFF-audio-rapat-operasional-hub-surabaya".repeat(20));
    await store.put("rec-1", 0, new Blob([audio], { type: "audio/webm" }));

    const raw = new Uint8Array((await store.rawForTest("rec-1", 0))!);
    const needle = new TextDecoder().decode(raw);
    expect(needle.includes("audio-rapat")).toBe(false); // tidak ada plaintext di disk
    expect(raw.byteLength).toBe(audio.byteLength + 16); // + tag GCM 16 byte

    const back = await store.take("rec-1", 0);
    expect(back.type).toBe("audio/webm");
    expect(new Uint8Array(await back.arrayBuffer())).toEqual(audio);
  });

  it("pending terurut & remove menghapus permanen", async () => {
    const store = new EncryptedChunkStore();
    for (const s of [3, 1, 2]) await store.put("rec-2", s, new Blob([`x${s}`]));
    expect((await store.pending()).filter((c) => c.recordingId === "rec-2").map((c) => c.seq)).toEqual([1, 2, 3]);
    await store.remove("rec-2", 1);
    expect((await store.pending()).filter((c) => c.recordingId === "rec-2").map((c) => c.seq)).toEqual([2, 3]);
    await expect(store.take("rec-2", 1)).rejects.toThrow();
  });

  it("kunci perangkat non-extractable", async () => {
    const store = new EncryptedChunkStore();
    await store.put("rec-3", 0, new Blob(["x"]));
    // @ts-expect-error akses privat untuk tes
    const key: CryptoKey = await store.key();
    expect(key.extractable).toBe(false);
    await expect(crypto.subtle.exportKey("raw", key)).rejects.toThrow();
  });

  it("niat selesai tersimpan di perangkat (tahan reload) dan bisa dihapus", async () => {
    const a = new EncryptedChunkStore();
    await a.markFinished("rec-f", 7);
    const b = new EncryptedChunkStore(); // instans baru = halaman dimuat ulang
    expect(await b.finishes()).toContainEqual({ recordingId: "rec-f", totalChunks: 7 });
    await b.clearFinished("rec-f");
    expect((await b.finishes()).some((f) => f.recordingId === "rec-f")).toBe(false);
  });

  it("update aplikasi (DB v1 -> v2) tidak menghapus potongan yang belum terunggah", async () => {
    const idb = new IDBFactory();
    await new Promise<void>((resolve, reject) => {
      const req = idb.open("mindminutes-recorder", 1);
      req.onupgradeneeded = () => {
        req.result.createObjectStore("keys");
        req.result.createObjectStore("chunks", { keyPath: ["recordingId", "seq"] }).put({ recordingId: "rec-lama", seq: 4, iv: new Uint8Array(12), data: new ArrayBuffer(1), mime: "audio/webm", createdAt: 0 });
      };
      req.onsuccess = () => { req.result.close(); resolve(); };
      req.onerror = () => reject(req.error);
    });
    const store = new EncryptedChunkStore(idb);
    expect(await store.pending()).toEqual([{ recordingId: "rec-lama", seq: 4 }]);
    await store.markFinished("rec-lama", 5);
    expect(await store.finishes()).toEqual([{ recordingId: "rec-lama", totalChunks: 5 }]);
  });
});
