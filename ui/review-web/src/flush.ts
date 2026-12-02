/** Simpanan yang masih tertunda (mis. catatan review dalam jeda simpan otomatis), dijalankan sebelum sesi berakhir. */
const pending = new Set<() => Promise<unknown>>();

export function registerFlush(fn: () => Promise<unknown>): () => void {
  pending.add(fn);
  return () => { pending.delete(fn); };
}

/** Jalankan semua; satu yang gagal tidak menghentikan yang lain. Hasil: true bila ada yang gagal tersimpan. */
export async function flushPending(): Promise<boolean> {
  const results = await Promise.allSettled([...pending].map((fn) => fn()));
  return results.some((r) => r.status === "rejected");
}
