import { HttpReviewClient, USER_TOKEN_KEY } from "./http";
import { MockReviewClient } from "./mock";
import type { ReviewClient } from "./types";

export * from "./types";
export { MockReviewClient } from "./mock";
export { USER_TOKEN_KEY } from "./http";

export function readToken(): string | null {
  try { return localStorage.getItem(USER_TOKEN_KEY); } catch { return null; }
}

/** VITE_ENGINE_URL kosong → mock (demo). */
export function createClient(): ReviewClient {
  const url = import.meta.env.VITE_ENGINE_URL as string | undefined;
  return url ? new HttpReviewClient(url.replace(/\/$/, ""), readToken) : new MockReviewClient();
}
