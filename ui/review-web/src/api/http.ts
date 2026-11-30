import {
  ApiError, type AccessEvent, type AuthConfig, type Candidate, type CandidatePatch, type Check, type ConsentPurpose, type DataRequest,
  type DataRequestKind, type MeetingDetail, type MeetingSummary, type Minutes, type MySegment, type PrivacyOverview, type PublishCheck,
  type PublishResult, type ReviewClient, type Segment,
} from "./types";

/** Token PoC (hanya bila engine mengizinkan, mis. dev tanpa IdP). Produksi: sesi cookie dari SSO. */
export const USER_TOKEN_KEY = "mm.userToken";

/**
 * Klien HTTP ke engine. UI & API SATU ORIGIN (reverse proxy / proxy Vite), sehingga:
 * - sesi = cookie HttpOnly SameSite=Strict yang tidak bisa dibaca JavaScript (aman dari pencurian token lewat XSS);
 * - setiap request membawa header `X-Requested-With` (syarat CSRF engine untuk metode yang mengubah data).
 */
export class HttpReviewClient implements ReviewClient {
  readonly mode = "http" as const;
  constructor(private readonly base: string, private readonly token: () => string | null) {}

  private async call<T>(path: string, init: RequestInit = {}, ok: number[] = []): Promise<{ status: number; body: T }> {
    const t = this.token();
    const res = await fetch(`${this.base}${path}`, {
      ...init,
      credentials: "same-origin",
      headers: {
        "X-Requested-With": "mindminutes",
        ...(init.body ? { "Content-Type": "application/json" } : {}),
        ...(t ? { Authorization: `Bearer ${t}` } : {}),
        ...init.headers,
      },
    });
    if (!res.ok && !ok.includes(res.status)) {
      let msg = res.statusText;
      try { msg = (await res.json()).detail ?? msg; } catch { /* bukan JSON */ }
      throw new ApiError(res.status, String(msg));
    }
    if (res.status === 204) return { status: 204, body: undefined as T };
    const ct = res.headers.get("content-type") ?? "";
    const attachment = (res.headers.get("content-disposition") ?? "").startsWith("attachment");
    return { status: res.status, body: (ct.includes("json") && !attachment ? await res.json() : await res.blob()) as T };
  }

  private req<T>(path: string, init: RequestInit = {}, ok: number[] = []) { return this.call<T>(`/v1/review${path}`, init, ok); }
  private async priv<T>(path: string, init: RequestInit = {}) { return (await this.call<T>(`/v1/privacy${path}`, init)).body; }

  async me() { return (await this.req<{ personId: string; displayName: string }>("/me")).body; }
  async listMeetings() { return (await this.req<MeetingSummary[]>("/meetings")).body; }
  async getMeeting(id: string) { return (await this.req<MeetingDetail>(`/meetings/${id}`)).body; }
  async transcript(id: string) { return (await this.req<Segment[]>(`/meetings/${id}/transcript`)).body; }
  async candidates(id: string) { return (await this.req<Candidate[]>(`/meetings/${id}/candidates`)).body; }
  async patchCandidate(cid: string, patch: CandidatePatch) {
    return (await this.req<Candidate>(`/candidates/${cid}`, { method: "PATCH", body: JSON.stringify(patch) })).body;
  }
  async createCandidate(mid: string, body: { kind: "decision" | "action"; quote: string; ownerParticipantId?: string; dueDate?: string }) {
    return (await this.req<Candidate>(`/meetings/${mid}/candidates`, { method: "POST", body: JSON.stringify(body) })).body;
  }
  async setClusterIdentity(mid: string, cluster: string, body: { participantId?: string; displayName?: string }) {
    return (await this.req<Segment[]>(`/meetings/${mid}/clusters/${encodeURIComponent(cluster)}/identity`, { method: "POST", body: JSON.stringify(body) })).body;
  }
  async patchSegment(sid: string, text: string) {
    return (await this.req<Segment>(`/segments/${sid}`, { method: "PATCH", body: JSON.stringify({ text }) })).body;
  }
  async putNotes(mid: string, notes: string) { await this.req(`/meetings/${mid}/notes`, { method: "PUT", body: JSON.stringify({ notes }) }); }
  async publishCheck(mid: string) { return (await this.req<PublishCheck>(`/meetings/${mid}/publish-check`)).body; }
  async publish(mid: string): Promise<PublishResult> {
    const { status, body } = await this.req<Minutes & { checks?: Check[] }>(`/meetings/${mid}/publish`, { method: "POST" }, [409]);
    return status === 409 ? { ok: false, checks: body.checks ?? [] } : { ok: true, minutes: body };
  }
  async minutes(mid: string) { return (await this.req<Minutes>(`/meetings/${mid}/minutes`)).body; }
  async audioUrl(mid: string, start: number, end: number) {
    const { body } = await this.req<Blob>(`/meetings/${mid}/audio?start=${start.toFixed(2)}&end=${end.toFixed(2)}`);
    return URL.createObjectURL(body);
  }

  async authConfig() { return (await this.call<AuthConfig>("/auth/config")).body; }
  async logout() { return (await this.call<{ logoutUrl: string | null }>("/auth/logout", { method: "POST" })).body.logoutUrl; }

  privacy() { return this.priv<PrivacyOverview>(""); }
  mySegments(mid: string) { return this.priv<MySegment[]>(`/meetings/${encodeURIComponent(mid)}/segments`); }
  withdrawConsent(p: ConsentPurpose) { return this.priv<PrivacyOverview>(`/consents/${p}/withdraw`, { method: "POST" }); }
  grantConsent(p: ConsentPurpose) { return this.priv<PrivacyOverview>(`/consents/${p}/grant`, { method: "POST" }); }
  pauseVoiceprint() { return this.priv<PrivacyOverview>("/voiceprint/pause", { method: "POST" }); }
  resumeVoiceprint() { return this.priv<PrivacyOverview>("/voiceprint/resume", { method: "POST" }); }
  deleteVoiceprint() { return this.priv<PrivacyOverview>("/voiceprint", { method: "DELETE" }); }
  async notMe(sid: string) { await this.req(`/segments/${sid}/not-me`, { method: "POST" }); }
  createDataRequest(body: { kind: DataRequestKind; meetingId?: string; details: string }) {
    return this.priv<DataRequest>("/requests", { method: "POST", body: JSON.stringify(body) });
  }
  accessLog() { return this.priv<AccessEvent[]>("/access-log"); }
  exportData() { return this.priv<Blob>("/export"); }
  consentReceipt(id: string) { return this.priv<Blob>(`/consents/${encodeURIComponent(id)}/receipt`); }
}
