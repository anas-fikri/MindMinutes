import { ApiError, type Candidate, type CandidatePatch, type Check, type MeetingDetail, type MeetingSummary, type Minutes, type PublishCheck, type PublishResult, type ReviewClient, type Segment } from "./types";

export const USER_TOKEN_KEY = "mm.userToken";

/** Client HTTP ke engine. Token pengguna (dev/PoC); produksi: token OIDC dari SSO perusahaan. */
export class HttpReviewClient implements ReviewClient {
  readonly mode = "http" as const;
  constructor(private readonly base: string, private readonly token: () => string | null) {}

  private async req<T>(path: string, init: RequestInit = {}, ok: number[] = []): Promise<{ status: number; body: T }> {
    const t = this.token();
    const res = await fetch(`${this.base}/v1/review${path}`, {
      ...init,
      headers: { ...(init.body ? { "Content-Type": "application/json" } : {}), ...(t ? { Authorization: `Bearer ${t}` } : {}), ...init.headers },
    });
    if (!res.ok && !ok.includes(res.status)) {
      let msg = res.statusText;
      try { msg = (await res.json()).detail ?? msg; } catch { /* bukan JSON */ }
      throw new ApiError(res.status, String(msg));
    }
    if (res.status === 204) return { status: 204, body: undefined as T };
    const ct = res.headers.get("content-type") ?? "";
    return { status: res.status, body: (ct.includes("json") ? await res.json() : await res.blob()) as T };
  }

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
}
