// Subset kontrak Engine API v1 yang dipakai perekam ruang rapat.
// Sumber: docs/architecture/00-pemisahan-engine-dan-uiux.md §3.
// UI tidak pernah menerima embedding/voiceprint: hanya status (P3).

export type ConsentState = "granted" | "pending" | "declined";
export type ConsentChannel = "app" | "qr" | "verbal_recorded";
export type BookmarkKind = "decision" | "action" | "important";
export type AiUsage = "default" | "local-ai" | "manual";

export interface Participant {
  id: string;
  displayName: string;
  kind: "employee" | "guest";
  present: boolean;
  /** Persetujuan rekaman (purpose=recording) untuk rapat ini. */
  recordingConsent: ConsentState;
  voiceprintActive: boolean;
}

export interface Meeting {
  id: string;
  title: string;
  roomName: string;
  startsAt: string; // ISO-8601
  sensitivity: "normal" | "confidential";
  retentionDaysAudio: number;
  aiUsage: AiUsage;
  noticeVersion: string;
  participants: Participant[];
}

export interface Bookmark {
  id: string;
  kind: BookmarkKind;
  /** Detik sejak rekaman dimulai (atau sejak Catatan Manual dimulai). */
  at: number;
  note?: string;
}

export type StartRecordingResult =
  | { ok: true; recordingId: string; /** Rekaman aktif dilanjutkan (tablet di-reload): potongan baru mulai dari sini. */ nextSeq: number }
  | { ok: false; reason: "consent_missing"; participantIds: string[] };

export interface GuestConsentLink {
  url: string;
  shortCode: string;
  expiresAt: string;
}

export interface EngineClient {
  readonly mode: "http" | "mock";
  listRoomMeetings(roomId: string): Promise<Meeting[]>;
  getMeeting(meetingId: string): Promise<Meeting>;
  setAttendance(meetingId: string, participantId: string, present: boolean): Promise<Participant[]>;
  addGuest(meetingId: string, displayName: string): Promise<Participant[]>;
  createGuestConsentLink(meetingId: string, participantId: string): Promise<GuestConsentLink>;
  /** Klip persetujuan lisan (bukti, Ps. 22 & 24), disimpan terpisah dari rekaman rapat. */
  submitVerbalConsent(meetingId: string, participantIds: string[], clip: Blob, noticeVersion: string): Promise<Participant[]>;
  refreshParticipants(meetingId: string): Promise<Participant[]>;
  /** Engine menolak (409 consent_missing) bila ada peserta hadir yang belum setuju. */
  startRecording(meetingId: string): Promise<StartRecordingResult>;
  uploadChunk(recordingId: string, seq: number, chunk: Blob): Promise<void>;
  addBookmark(meetingId: string, bookmark: Bookmark): Promise<void>;
  removeBookmark(meetingId: string, bookmarkId: string): Promise<void>;
  finishRecording(recordingId: string, totalChunks: number): Promise<void>;
  saveManualNotes(meetingId: string, notes: string, bookmarks: Bookmark[]): Promise<void>;
}
