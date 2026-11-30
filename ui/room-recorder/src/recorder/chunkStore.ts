/**
 * Penyimpanan sementara potongan audio di perangkat ruangan, terenkripsi AES-GCM 256.
 *
 * - Kunci dibuat sekali per perangkat sebagai CryptoKey NON-EXTRACTABLE dan disimpan di IndexedDB:
 *   JavaScript (termasuk ekstensi/serangan XSS biasa) tidak bisa membaca bahan kuncinya.
 * - Potongan dihapus segera setelah berhasil diunggah (minimisasi data, Ps. 16).
 * - Tujuan: rekaman tidak hilang saat jaringan putus, tanpa menyimpan audio plaintext di disk tablet.
 */
export interface ChunkRef { recordingId: string; seq: number }
export interface ChunkStoreLike {
  put(recordingId: string, seq: number, blob: Blob): Promise<void>;
  pending(): Promise<ChunkRef[]>;
  take(recordingId: string, seq: number): Promise<Blob>;
  remove(recordingId: string, seq: number): Promise<void>;
}

interface StoredChunk extends ChunkRef { iv: Uint8Array; data: ArrayBuffer; mime: string; createdAt: number }

const DB_NAME = "mindminutes-recorder";
const KEY_ID = "device-aes-gcm";

function promisify<T>(req: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export class EncryptedChunkStore implements ChunkStoreLike {
  private dbP: Promise<IDBDatabase> | null = null;
  private keyP: Promise<CryptoKey> | null = null;

  constructor(private readonly idb: IDBFactory = indexedDB, private readonly subtle: SubtleCrypto = crypto.subtle) {}

  private db(): Promise<IDBDatabase> {
    this.dbP ??= new Promise((resolve, reject) => {
      const req = this.idb.open(DB_NAME, 1);
      req.onupgradeneeded = () => {
        const db = req.result;
        db.createObjectStore("keys");
        db.createObjectStore("chunks", { keyPath: ["recordingId", "seq"] });
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
    return this.dbP;
  }

  private key(): Promise<CryptoKey> {
    this.keyP ??= (async () => {
      const db = await this.db();
      const existing = await promisify(db.transaction("keys").objectStore("keys").get(KEY_ID)) as CryptoKey | undefined;
      if (existing) return existing;
      const k = await this.subtle.generateKey({ name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);
      try {
        await promisify(db.transaction("keys", "readwrite").objectStore("keys").put(k, KEY_ID));
      } catch {
        // Browser yang tidak bisa menyimpan CryptoKey: kunci hanya di memori (potongan tak terbaca setelah reload).
      }
      return k;
    })();
    return this.keyP;
  }

  async put(recordingId: string, seq: number, blob: Blob): Promise<void> {
    const [db, key] = await Promise.all([this.db(), this.key()]);
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const data = await this.subtle.encrypt({ name: "AES-GCM", iv }, key, await blob.arrayBuffer());
    const rec: StoredChunk = { recordingId, seq, iv, data, mime: blob.type || "audio/webm", createdAt: Date.now() };
    await promisify(db.transaction("chunks", "readwrite").objectStore("chunks").put(rec));
  }

  async pending(): Promise<ChunkRef[]> {
    const db = await this.db();
    const keys = (await promisify(db.transaction("chunks").objectStore("chunks").getAllKeys())) as [string, number][];
    return keys.map(([recordingId, seq]) => ({ recordingId, seq })).sort((a, b) => a.recordingId.localeCompare(b.recordingId) || a.seq - b.seq);
  }

  async take(recordingId: string, seq: number): Promise<Blob> {
    const [db, key] = await Promise.all([this.db(), this.key()]);
    const rec = (await promisify(db.transaction("chunks").objectStore("chunks").get([recordingId, seq]))) as StoredChunk | undefined;
    if (!rec) throw new Error(`chunk ${recordingId}#${seq} tidak ada`);
    const plain = await this.subtle.decrypt({ name: "AES-GCM", iv: new Uint8Array(rec.iv) }, key, rec.data);
    return new Blob([plain], { type: rec.mime });
  }

  async remove(recordingId: string, seq: number): Promise<void> {
    const db = await this.db();
    await promisify(db.transaction("chunks", "readwrite").objectStore("chunks").delete([recordingId, seq]));
  }

  /** Untuk tes/audit: data mentah yang tersimpan (harus ciphertext). */
  async rawForTest(recordingId: string, seq: number): Promise<ArrayBuffer | undefined> {
    const db = await this.db();
    const rec = (await promisify(db.transaction("chunks").objectStore("chunks").get([recordingId, seq]))) as StoredChunk | undefined;
    return rec?.data;
  }
}
