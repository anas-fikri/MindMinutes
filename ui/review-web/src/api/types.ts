// Kontrak API review v1 (engine/src/mindminutes_engine/api/notulis.py). Server = otoritas aturan terbit.

export type IdentitySource = "voiceprint" | "name_mention" | "manual" | "unknown";
export type CandidateStatus = "suggested" | "confirmed" | "dismissed";

export interface MeetingSummary {
  id: string; title: string; startsAt: string; roomName: string;
  status: "processing" | "ready_for_review" | "published" | "failed"; mode: string | null; pendingItems: number;
}

export interface ReviewParticipant { id: string; personId: string | null; displayName: string; kind: "employee" | "guest" }

export interface MeetingDetail {
  id: string; title: string; startsAt: string; roomName: string; status: MeetingSummary["status"]; mode: string | null;
  sensitivity: "normal" | "confidential"; aiUsage: "default" | "local-ai" | "manual"; retentionDaysAudio: number;
  agenda: string; reviewNotes: string; audioAvailable: boolean; participants: ReviewParticipant[];
}

export interface Segment {
  id: string; start: number; end: number; text: string; clusterId: string; displayName: string;
  identitySource: IdentitySource; confidence: number | null; overlap: boolean; needsReview: boolean;
  flags: string[]; corrections: Array<{ from: string; to: string; rule: string }>;
}

export interface Candidate {
  id: string; kind: "decision" | "action"; quote: string; segmentIds: string[];
  ownerName: string | null; ownerSource: string | null; ownerParticipantId: string | null; dueDate: string | null;
  matchedRules: string[]; score: number; origin: "bookmark" | "rule" | "manual"; status: CandidateStatus;
}

export interface CandidatePatch {
  status?: CandidateStatus; quote?: string; ownerParticipantId?: string; clearOwner?: boolean; dueDate?: string; clearDue?: boolean;
}

export interface Check { id: string; label: string; ok: boolean; required: boolean; count: number }
export interface PublishCheck { ok: boolean; checks: Check[] }

export interface MinutesSnapshot {
  meetingId: string; title: string; startsAt: string; roomName: string; mode: string | null; aiUsage: string;
  participants: string[]; agenda: string[]; decisions: Array<{ text: string }>;
  actions: Array<{ text: string; owner: string | null; due: string | null }>; notes: string; publishedBy: string; publishedAt: string;
}
export interface Minutes { id: string; version: number; publishedAt: string; snapshot: MinutesSnapshot }

export type PublishResult = { ok: true; minutes: Minutes } | { ok: false; checks: Check[] };

// --- Login & Privasi Saya (engine: api/auth.py, api/privacy.py) ---
export interface AuthConfig { oidc: boolean; userTokens: boolean }
export type StandingState = "granted" | "not_granted" | "none";
export type ConsentPurpose = "recording" | "voiceprint" | "local_ai_summary";

export interface ConsentItem {
  id: string; purpose: string; scope: string; meetingTitle: string | null; granted: boolean; channel: string;
  noticeVersion: string; decidedAt: string; withdrawnAt: string | null;
}
export interface VoiceprintStatus {
  enrolled: boolean; createdAt: string | null; lastUsedAt: string | null; autoDeleteAt: string | null; paused: boolean; consent: StandingState;
}
export interface MyMeeting {
  meetingId: string; title: string; startsAt: string; status: string; role: "organizer" | "participant";
  mySegments: number; bySource: Record<string, number>; notMeReported: number;
}
export interface MySegment { id: string; start: number; end: number; text: string; identitySource: IdentitySource; confidence: number | null }
export type DataRequestKind = "correction" | "erasure" | "restriction" | "objection" | "other";
export interface DataRequest {
  id: string; kind: DataRequestKind; meetingId: string | null; meetingTitle: string | null; details: string;
  status: "open" | "in_progress" | "done" | "rejected"; createdAt: string; dueAt: string; resolvedAt: string | null; resolution: string;
}
export interface AccessEvent { at: string; actor: string; action: string; meetingTitle: string | null; detail: Record<string, unknown> }
export interface PrivacyOverview {
  personId: string; displayName: string; email: string | null; standing: Record<ConsentPurpose, StandingState>;
  voiceprint: VoiceprintStatus; consents: ConsentItem[]; meetings: MyMeeting[]; requests: DataRequest[]; dsrSlaHours: number;
}

export class ApiError extends Error {
  constructor(public readonly status: number, message: string) { super(message); }
}

export interface ReviewClient {
  readonly mode: "http" | "mock";
  me(): Promise<{ personId: string; displayName: string }>;
  listMeetings(): Promise<MeetingSummary[]>;
  getMeeting(id: string): Promise<MeetingDetail>;
  transcript(id: string): Promise<Segment[]>;
  candidates(id: string): Promise<Candidate[]>;
  patchCandidate(candidateId: string, patch: CandidatePatch): Promise<Candidate>;
  createCandidate(meetingId: string, body: { kind: "decision" | "action"; quote: string; ownerParticipantId?: string; dueDate?: string }): Promise<Candidate>;
  setClusterIdentity(meetingId: string, clusterId: string, body: { participantId?: string; displayName?: string }): Promise<Segment[]>;
  patchSegment(segmentId: string, text: string): Promise<Segment>;
  putNotes(meetingId: string, notes: string): Promise<void>;
  publishCheck(meetingId: string): Promise<PublishCheck>;
  publish(meetingId: string): Promise<PublishResult>;
  minutes(meetingId: string): Promise<Minutes>;
  /** URL objek (blob) untuk potongan audio ≤60 dtk; ApiError 410 bila audio sudah dihapus. */
  audioUrl(meetingId: string, start: number, end: number): Promise<string>;

  // Login
  authConfig(): Promise<AuthConfig>;
  /** Mengakhiri sesi; mengembalikan URL logout IdP (bila ada) untuk dinavigasi. */
  logout(): Promise<string | null>;

  // Privasi Saya (hak subjek data)
  privacy(): Promise<PrivacyOverview>;
  mySegments(meetingId: string): Promise<MySegment[]>;
  withdrawConsent(purpose: ConsentPurpose): Promise<PrivacyOverview>;
  grantConsent(purpose: ConsentPurpose): Promise<PrivacyOverview>;
  pauseVoiceprint(): Promise<PrivacyOverview>;
  resumeVoiceprint(): Promise<PrivacyOverview>;
  deleteVoiceprint(): Promise<PrivacyOverview>;
  notMe(segmentId: string): Promise<void>;
  createDataRequest(body: { kind: DataRequestKind; meetingId?: string; details: string }): Promise<DataRequest>;
  accessLog(): Promise<AccessEvent[]>;
  exportData(): Promise<Blob>;
  consentReceipt(consentId: string): Promise<Blob>;
}
