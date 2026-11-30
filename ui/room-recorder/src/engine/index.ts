import { HttpEngineClient } from "./http";
import { MockEngine } from "./mock";
import type { EngineClient } from "./types";

export * from "./types";
export { MockEngine } from "./mock";

const DEVICE_TOKEN_KEY = "mm.deviceToken";

/** VITE_ENGINE_URL kosong → mock engine (pengembangan/demo). */
export function createEngine(): EngineClient {
  const url = import.meta.env.VITE_ENGINE_URL as string | undefined;
  if (!url) return new MockEngine();
  return new HttpEngineClient(url.replace(/\/$/, ""), () => {
    try { return localStorage.getItem(DEVICE_TOKEN_KEY); } catch { return null; }
  });
}

export const ROOM_ID = (import.meta.env.VITE_ROOM_ID as string | undefined) ?? "room-merapi-3";
