import type { Bookmark, EngineClient, Meeting, Participant, StartRecordingResult } from "./types";

/**
 * Engine tiruan untuk pengembangan & demo tanpa backend.
 * Meniru aturan penegakan Engine: rekaman ditolak bila ada peserta hadir yang belum setuju (D-003).
 * Data contoh fiktif.
 */
export class MockEngine implements EngineClient {
  readonly mode = "mock" as const;
  private meetings = new Map<string, Meeting>();
  private seq = 0;
  readonly uploaded = new Map<string, number[]>();
  /** Rekaman aktif per rapat (seperti engine): Mulai lagi setelah reload melanjutkan rekaman yang sama. */
  private readonly active = new Map<string, string>();
  readonly finished: string[] = [];
  readonly bookmarks = new Map<string, Bookmark[]>();
  readonly verbalClips: Array<{ meetingId: string; participantIds: string[]; bytes: number }> = [];
  /** Untuk demo: tamu yang "memindai QR" akan setuju setelah refresh berikutnya. */
  private pendingQrGrants = new Set<string>();

  constructor(private readonly latencyMs = 120) {
    const today = new Date();
    const at = (h: number, m: number) => new Date(today.getFullYear(), today.getMonth(), today.getDate(), h, m).toISOString();
    const p = (id: string, displayName: string, kind: Participant["kind"], consent: Participant["recordingConsent"], vp = true): Participant =>
      ({ id, displayName, kind, present: true, recordingConsent: consent, voiceprintActive: kind === "employee" && vp });
    this.meetings.set("m-ops", {
      id: "m-ops", title: "Rapat Operasional Hub Surabaya", roomName: "Ruang Merapi · Lt. 3", startsAt: at(9, 0),
      sensitivity: "normal", retentionDaysAudio: 30, aiUsage: "default", noticeVersion: "v1.2",
      participants: [
        p("u-rina", "Rina Wulandari", "employee", "granted"),
        p("u-budi", "Budi Santoso", "employee", "granted"),
        p("u-andi", "Andi Pratama", "employee", "granted", false),
        p("u-sari", "Sari Dewi", "employee", "granted"),
        p("u-yudi", "Yudi Hartono", "employee", "granted"),
        p("g-1", "Tamu 1 (vendor armada)", "guest", "pending"),
      ],
    });
    this.meetings.set("m-sla", {
      id: "m-sla", title: "Review SLA Pengiriman Mingguan", roomName: "Ruang Merapi · Lt. 3", startsAt: at(13, 30),
      sensitivity: "confidential", retentionDaysAudio: 7, aiUsage: "default", noticeVersion: "v1.2",
      participants: [
        p("u-rina", "Rina Wulandari", "employee", "granted"),
        p("u-dewi", "Dewi Lestari", "employee", "declined"),
        p("u-yudi", "Yudi Hartono", "employee", "granted"),
      ],
    });
  }

  private wait<T>(v: T): Promise<T> {
    return new Promise((r) => setTimeout(() => r(structuredClone(v)), this.latencyMs));
  }
  private m(id: string): Meeting {
    const m = this.meetings.get(id);
    if (!m) throw new Error(`meeting ${id} tidak ada`);
    return m;
  }

  listRoomMeetings() { return this.wait([...this.meetings.values()]); }
  getMeeting(id: string) { return this.wait(this.m(id)); }

  setAttendance(meetingId: string, participantId: string, present: boolean) {
    const m = this.m(meetingId);
    m.participants = m.participants.map((x) => (x.id === participantId ? { ...x, present } : x));
    return this.wait(m.participants);
  }

  addGuest(meetingId: string, displayName: string) {
    const m = this.m(meetingId);
    const n = m.participants.filter((x) => x.kind === "guest").length + 1;
    m.participants = [...m.participants, {
      id: `g-${Date.now()}`, displayName: displayName.trim() || `Tamu ${n}`, kind: "guest", present: true,
      recordingConsent: "pending", voiceprintActive: false,
    }];
    return this.wait(m.participants);
  }

  createGuestConsentLink(meetingId: string, participantId: string) {
    const code = Math.random().toString(36).slice(2, 6).toUpperCase();
    this.pendingQrGrants.add(`${meetingId}:${participantId}`);
    return this.wait({ url: `https://mm.local/s/${code}`, shortCode: code, expiresAt: new Date(Date.now() + 15 * 60_000).toISOString() });
  }

  /** Demo saja: tandai tamu sudah memindai QR & setuju. */
  simulateGuestScan(meetingId: string, participantId: string) {
    if (!this.pendingQrGrants.has(`${meetingId}:${participantId}`)) return;
    const m = this.m(meetingId);
    m.participants = m.participants.map((x) => (x.id === participantId ? { ...x, recordingConsent: "granted" } : x));
  }

  submitVerbalConsent(meetingId: string, participantIds: string[], clip: Blob) {
    const m = this.m(meetingId);
    this.verbalClips.push({ meetingId, participantIds, bytes: clip.size });
    m.participants = m.participants.map((x) => (participantIds.includes(x.id) ? { ...x, recordingConsent: "granted" } : x));
    return this.wait(m.participants);
  }

  refreshParticipants(meetingId: string) { return this.wait(this.m(meetingId).participants); }

  startRecording(meetingId: string): Promise<StartRecordingResult> {
    const missing = this.m(meetingId).participants.filter((x) => x.present && x.recordingConsent !== "granted").map((x) => x.id);
    if (missing.length) return this.wait({ ok: false as const, reason: "consent_missing" as const, participantIds: missing });
    const active = this.active.get(meetingId);
    if (active) return this.wait({ ok: true as const, recordingId: active, nextSeq: Math.max(-1, ...(this.uploaded.get(active) ?? [])) + 1 });
    const recordingId = `rec-${meetingId}-${++this.seq}`;
    this.active.set(meetingId, recordingId);
    return this.wait({ ok: true as const, recordingId, nextSeq: 0 });
  }

  async uploadChunk(recordingId: string, seq: number) {
    await this.wait(null);
    this.uploaded.set(recordingId, [...(this.uploaded.get(recordingId) ?? []), seq]);
  }
  async addBookmark(meetingId: string, b: Bookmark) {
    await this.wait(null);
    this.bookmarks.set(meetingId, [...(this.bookmarks.get(meetingId) ?? []), b]);
  }
  async removeBookmark(meetingId: string, id: string) {
    await this.wait(null);
    this.bookmarks.set(meetingId, (this.bookmarks.get(meetingId) ?? []).filter((b) => b.id !== id));
  }
  async finishRecording(recordingId: string) {
    await this.wait(null);
    for (const [m, r] of this.active) if (r === recordingId) this.active.delete(m);
    this.finished.push(recordingId);
  }
  async saveManualNotes() { await this.wait(null); }
}
