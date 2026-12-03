import type { Bookmark, EngineClient, GuestConsentLink, Meeting, Participant, StartRecordingResult } from "./types";

/**
 * Client HTTP ke Engine (on-prem). Jalur mengikuti kontrak v1.
 * Otorisasi: token perangkat ruangan (hasil pairing oleh admin), BUKAN akun pengguna.
 * Semua aturan kepatuhan ditegakkan Engine, client hanya meneruskan.
 */
export class HttpEngineClient implements EngineClient {
  readonly mode = "http" as const;

  constructor(
    private readonly baseUrl: string,
    private readonly deviceToken: () => string | null,
  ) {}

  private async req<T>(path: string, init: RequestInit = {}, okStatuses: number[] = []): Promise<{ status: number; body: T }> {
    const token = this.deviceToken();
    const res = await fetch(`${this.baseUrl}/v1${path}`, {
      ...init,
      headers: {
        ...(init.body instanceof Blob || init.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...init.headers,
      },
    });
    if (!res.ok && !okStatuses.includes(res.status)) {
      throw new EngineError(res.status, await res.text().catch(() => ""));
    }
    const text = await res.text();
    return { status: res.status, body: (text ? JSON.parse(text) : undefined) as T };
  }

  async listRoomMeetings(roomId: string) {
    return (await this.req<Meeting[]>(`/rooms/${encodeURIComponent(roomId)}/meetings?day=today`)).body;
  }
  async getMeeting(meetingId: string) {
    return (await this.req<Meeting>(`/meetings/${meetingId}`)).body;
  }
  async setAttendance(meetingId: string, participantId: string, present: boolean) {
    return (await this.req<Participant[]>(`/meetings/${meetingId}/participants/${participantId}/attendance`, {
      method: "PUT", body: JSON.stringify({ present }),
    })).body;
  }
  async addGuest(meetingId: string, displayName: string) {
    return (await this.req<Participant[]>(`/meetings/${meetingId}/guests`, { method: "POST", body: JSON.stringify({ displayName }) })).body;
  }
  async createGuestConsentLink(meetingId: string, participantId: string) {
    return (await this.req<GuestConsentLink>(`/meetings/${meetingId}/participants/${participantId}/consent-link`, { method: "POST" })).body;
  }
  async submitVerbalConsent(meetingId: string, participantIds: string[], clip: Blob, noticeVersion: string) {
    const form = new FormData();
    form.append("clip", clip, "consent.webm");
    form.append("participantIds", JSON.stringify(participantIds));
    form.append("noticeVersion", noticeVersion);
    return (await this.req<Participant[]>(`/meetings/${meetingId}/consents/verbal`, { method: "POST", body: form })).body;
  }
  async refreshParticipants(meetingId: string) {
    return (await this.req<Participant[]>(`/meetings/${meetingId}/participants`)).body;
  }
  async startRecording(meetingId: string): Promise<StartRecordingResult> {
    const { status, body } = await this.req<{ recordingId?: string; nextSeq?: number; participantIds?: string[] }>(
      `/meetings/${meetingId}/recordings`, { method: "POST" }, [409],
    );
    if (status === 409) return { ok: false, reason: "consent_missing", participantIds: body.participantIds ?? [] };
    return { ok: true, recordingId: body.recordingId!, nextSeq: body.nextSeq ?? 0 };
  }
  async uploadChunk(recordingId: string, seq: number, chunk: Blob) {
    await this.req(`/recordings/${recordingId}/chunks/${seq}`, { method: "PUT", body: chunk, headers: { "Content-Type": chunk.type || "audio/webm" } });
  }
  async addBookmark(meetingId: string, bookmark: Bookmark) {
    await this.req(`/meetings/${meetingId}/bookmarks`, { method: "POST", body: JSON.stringify(bookmark) });
  }
  async removeBookmark(meetingId: string, bookmarkId: string) {
    await this.req(`/meetings/${meetingId}/bookmarks/${bookmarkId}`, { method: "DELETE" });
  }
  async finishRecording(recordingId: string, totalChunks: number) {
    await this.req(`/recordings/${recordingId}/finish`, { method: "POST", body: JSON.stringify({ totalChunks }) });
  }
  async saveManualNotes(meetingId: string, notes: string, bookmarks: Bookmark[]) {
    await this.req(`/meetings/${meetingId}/manual-notes`, { method: "PUT", body: JSON.stringify({ notes, bookmarks }) });
  }
}

export class EngineError extends Error {
  constructor(public readonly status: number, body: string) {
    super(`Engine ${status}: ${body.slice(0, 200)}`);
  }
}
