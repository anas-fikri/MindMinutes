import {
  ApiError, type AccessEvent, type AdminSettings, type AdminUser, type AuditPage, type AuditVerify, type AuthConfig, type Candidate,
  type CandidatePatch, type Check, type ConsentPurpose, type DataRequest, type DataRequestKind, type DeviceInfo, type DpoSummary, type DsrItem,
  type GlossaryItem, type Me, type MeetingDetail, type MeetingSummary, type Minutes, type MySegment, type PrivacyOverview, type PublishCheck,
  type PublishResult, type RegistrationPolicy, type RetentionInfo, type ReviewClient, type Role, type Room, type Segment, type EnrollResult,
  SESSION_EXPIRED_EVENT, type SessionStatus, type MinutesVersion,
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
        // JSON hanya untuk body string; FormData (unggah audio) menentukan boundary multipart sendiri.
        ...(typeof init.body === "string" ? { "Content-Type": "application/json" } : {}),
        ...(t ? { Authorization: `Bearer ${t}` } : {}),
        ...init.headers,
      },
    });
    if (!res.ok && !ok.includes(res.status)) {
      let msg = res.statusText, reason: string | undefined, data: Record<string, unknown> | undefined;
      try {
        const b = await res.json();
        data = b;
        reason = typeof b.reason === "string" ? b.reason : typeof b.detail === "string" ? b.detail : undefined;
        msg = typeof b.detail === "string" ? b.detail : msg;
      } catch { /* bukan JSON */ }
      if (res.status === 401 && !path.startsWith("/auth/")) window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
      throw new ApiError(res.status, String(msg), reason, data);
    }
    if (res.status === 204) return { status: 204, body: undefined as T };
    const ct = res.headers.get("content-type") ?? "";
    const attachment = (res.headers.get("content-disposition") ?? "").startsWith("attachment");
    return { status: res.status, body: (ct.includes("json") && !attachment ? await res.json() : await res.blob()) as T };
  }

  private req<T>(path: string, init: RequestInit = {}, ok: number[] = []) { return this.call<T>(`/v1/review${path}`, init, ok); }
  private async priv<T>(path: string, init: RequestInit = {}) { return (await this.call<T>(`/v1/privacy${path}`, init)).body; }

  async me() { return (await this.req<Me>("/me")).body; }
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
  async publish(mid: string, correctionNote?: string): Promise<PublishResult> {
    const init: RequestInit = { method: "POST", ...(correctionNote !== undefined ? { body: JSON.stringify({ correctionNote }) } : {}) };
    const { status, body } = await this.req<Minutes & { checks?: Check[]; reason?: string }>(`/meetings/${mid}/publish`, init, [409]);
    if (status === 409 && body.reason !== "checks_failed") throw new ApiError(409, body.reason ?? "conflict", body.reason); // mis. concurrent_publish
    return status === 409 ? { ok: false, checks: body.checks ?? [] } : { ok: true, minutes: body };
  }
  async minutes(mid: string, version?: number) { return (await this.req<Minutes>(`/meetings/${mid}/minutes${version ? `?version=${version}` : ""}`)).body; }
  async minutesVersions(mid: string) { return (await this.req<MinutesVersion[]>(`/meetings/${mid}/minutes/versions`)).body; }
  async reopen(mid: string) { return (await this.req<MeetingDetail>(`/meetings/${mid}/reopen`, { method: "POST" })).body; }
  async audioUrl(mid: string, start: number, end: number) {
    const { body } = await this.req<Blob>(`/meetings/${mid}/audio?start=${start.toFixed(2)}&end=${end.toFixed(2)}`);
    return URL.createObjectURL(body);
  }

  async authConfig() { return (await this.call<AuthConfig>("/auth/config")).body; }
  async logout() { return (await this.call<{ logoutUrl: string | null }>("/auth/logout", { method: "POST" })).body.logoutUrl; }
  async sessionStatus() { return (await this.call<SessionStatus>("/auth/session")).body; }
  async extendSession() { return (await this.call<SessionStatus>("/auth/session/extend", { method: "POST" })).body; }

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
  enrollVoiceprint(audio: Blob, ambient: Blob, noticeVersion: string) {
    const fd = new FormData();
    fd.append("audio", audio, "rekaman.webm");
    fd.append("ambient", ambient, "hening.webm");
    fd.append("consent", "granted");
    fd.append("noticeVersion", noticeVersion);
    return this.priv<EnrollResult>("/voiceprint/enroll", { method: "POST", body: fd });
  }

  private async post<T>(path: string, body?: unknown, method = "POST") {
    return (await this.call<T>(path, { method, ...(body === undefined ? {} : { body: JSON.stringify(body) }) })).body;
  }
  loginPassword(email: string, password: string) { return this.post<Me>("/auth/login", { email, password }); }
  registerStart(email: string) { return this.post<{ message: string }>("/auth/register/start", { email }); }
  registerComplete(body: { email: string; code: string; displayName: string; password: string }) { return this.post<Me>("/auth/register/complete", body); }
  forgotPassword(email: string) { return this.post<{ message: string }>("/auth/password/forgot", { email }); }
  async resetPassword(body: { email: string; code: string; password: string }) { await this.post("/auth/password/reset", body); }

  private adm<T>(path: string, init: RequestInit = {}) { return this.call<T>(`/v1/admin${path}`, init).then((r) => r.body); }
  adminUsers(q = "") { return this.adm<AdminUser[]>(`/users?q=${encodeURIComponent(q)}`); }
  adminCreateUser(body: { displayName: string; email: string }) { return this.post<AdminUser>("/v1/admin/users", body); }
  adminPatchUser(id: string, body: { active?: boolean; displayName?: string }) { return this.post<AdminUser>(`/v1/admin/users/${encodeURIComponent(id)}`, body, "PATCH"); }
  adminSetRoles(id: string, roles: Role[]) { return this.post<AdminUser>(`/v1/admin/users/${encodeURIComponent(id)}/roles`, { roles }, "PUT"); }
  adminRevokeSessions(id: string) { return this.post<{ revoked: number }>(`/v1/admin/users/${encodeURIComponent(id)}/revoke-sessions`); }
  adminSettings() { return this.adm<AdminSettings>("/settings"); }
  adminAddDomain(domain: string) { return this.post<{ domains: string[] }>("/v1/admin/domains", { domain }); }
  adminRemoveDomain(domain: string) { return this.post<{ domains: string[] }>(`/v1/admin/domains/${encodeURIComponent(domain)}`, undefined, "DELETE"); }
  adminSetRegistration(policy: RegistrationPolicy) { return this.post<{ registration: RegistrationPolicy }>("/v1/admin/settings/registration", { policy }, "PUT"); }
  adminRooms() { return this.adm<Room[]>("/rooms"); }
  adminDevices() { return this.adm<DeviceInfo[]>("/devices"); }
  adminPairDevice(body: { roomId: string; label: string }) { return this.post<{ device: DeviceInfo; token: string }>("/v1/admin/devices", body); }
  adminRevokeDevice(id: string) { return this.post<DeviceInfo>(`/v1/admin/devices/${encodeURIComponent(id)}/revoke`); }
  adminGlossary() { return this.adm<GlossaryItem[]>("/glossary"); }
  adminAddGlossary(body: { canonical: string; variants: string[]; lang: string; type?: string }) { return this.post<GlossaryItem>("/v1/admin/glossary", body); }
  async adminDeleteGlossary(id: number) { await this.post(`/v1/admin/glossary/${id}`, undefined, "DELETE"); }
  adminRetention() { return this.adm<RetentionInfo>("/retention"); }

  private dpo<T>(path: string) { return this.call<T>(`/v1/dpo${path}`).then((r) => r.body); }
  dpoSummary() { return this.dpo<DpoSummary>("/summary"); }
  dpoRequests(status: "active" | "closed" | "all") { return this.dpo<DsrItem[]>(`/requests?status=${status}`); }
  dpoUpdateRequest(id: string, body: { status: "in_progress" | "done" | "rejected"; resolution?: string }) {
    return this.post<DsrItem>(`/v1/dpo/requests/${encodeURIComponent(id)}`, body, "PATCH");
  }
  dpoAudit(f: { action?: string; q?: string; before?: number | null; limit?: number }) {
    const p = new URLSearchParams();
    if (f.action) p.set("action", f.action);
    if (f.q) p.set("q", f.q);
    if (f.before) p.set("before", String(f.before));
    p.set("limit", String(f.limit ?? 50));
    return this.dpo<AuditPage>(`/audit?${p}`);
  }
  dpoAuditActions() { return this.dpo<string[]>("/audit/actions"); }
  dpoAuditVerify() { return this.dpo<AuditVerify>("/audit/verify"); }
}
