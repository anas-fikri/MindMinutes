// @vitest-environment node
import "fake-indexeddb/auto";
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
});
