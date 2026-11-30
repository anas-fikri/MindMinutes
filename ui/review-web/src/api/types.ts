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
}
