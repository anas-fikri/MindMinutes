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
  /** Versi terbit terakhir; terisi saat rapat dibuka lagi untuk koreksi. */
  publishedVersion?: number | null;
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
  /** Hanya versi 2 dst.: alasan koreksi dan versi yang digantikan. */
  correctionNote?: string; previousVersion?: number;
}
export interface Minutes { id: string; version: number; publishedAt: string; snapshot: MinutesSnapshot; canReopen?: boolean }
export interface MinutesVersion { version: number; publishedAt: string; publishedBy: string; correctionNote: string | null }

export type PublishResult = { ok: true; minutes: Minutes } | { ok: false; checks: Check[] };

// --- Login & Privasi Saya (engine: api/auth.py, api/privacy.py) ---
export type RegistrationPolicy = "open" | "directory" | "off";
export interface AuthConfig { oidc: boolean; userTokens: boolean; password?: boolean; registration?: RegistrationPolicy; domains?: string[] }
/** Batas sesi cookie (engine): habis idle atau absolut, mana yang lebih dulu. */
/** Sisa detik dihitung engine; UI memakainya (bukan stempel waktu) agar tidak terpengaruh jam klien yang meleset. */
export interface SessionStatus { idleExpiresAt: string; absoluteExpiresAt: string; idleMinutes: number; idleRemainingS: number; absoluteRemainingS: number }
/** Dikirim ke window saat request di tengah pemakaian ditolak 401 (sesi habis/dicabut). */
export const SESSION_EXPIRED_EVENT = "mm:session-expired";
export type Role = "admin" | "dpo";
export interface Me { personId: string; displayName: string; email?: string | null; roles?: Role[] }
export type StandingState = "granted" | "not_granted" | "none";
export type ConsentPurpose = "recording" | "voiceprint" | "local_ai_summary";

export interface ConsentItem {
  id: string; purpose: string; scope: string; meetingTitle: string | null; granted: boolean; channel: string;
  noticeVersion: string; decidedAt: string; withdrawnAt: string | null;
}
export interface VoiceprintStatus {
  enrolled: boolean; createdAt: string | null; lastUsedAt: string | null; autoDeleteAt: string | null; paused: boolean; consent: StandingState;
  /** Server punya model embedding lokal → wizard bisa dipakai. */
  enrollAvailable?: boolean;
  /** Versi pemberitahuan yang disetujui di wizard (engine menolak versi lain). */
  noticeVersion?: string;
}
/** Metrik kualitas rekaman sidik suara dari engine (angka saja; audio tidak disimpan). */
export interface EnrollQuality {
  duration_s?: number; speech_s?: number; level_db?: number; noise_db?: number; snr_db?: number; clip_ratio?: number;
  consistency?: number | null; ambient_speech_s?: number | null; ambient_level_db?: number | null;
}
export interface EnrollResult { overview: PrivacyOverview; quality: EnrollQuality }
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

// --- Konsol Admin (engine: api/admin.py) ---
export interface AdminUser {
  id: string; displayName: string; email: string | null; active: boolean; roles: Role[]; hasPassword: boolean; sso: boolean; lastLoginAt: string | null;
}
export interface AdminSettings { registration: RegistrationPolicy; domains: string[]; oidc: boolean; sessionIdleMinutes: number; sessionMaxHours: number; mail: string }
export interface Room { id: string; name: string }
export interface DeviceInfo { id: string; roomId: string; roomName: string; label: string; createdAt: string; lastSeenAt: string | null; revokedAt: string | null }
export interface GlossaryItem { id: number; canonical: string; variants: string[]; lang: string; type: string }
export interface RetentionInfo {
  audioDaysDefault: number; confidentialPurgeOnPublish: boolean; voiceprintIdleDays: number; sessionIdleMinutes: number; sessionMaxHours: number;
  dsrSlaHours: number; recordingsWithAudio: number; lastPurgeAt: string | null;
}

// --- Konsol DPO (engine: api/dpo.py) ---
export type SlaState = "overdue" | "soon" | "ok" | "done";
export interface DsrItem {
  id: string; kind: DataRequestKind; status: DataRequest["status"]; sla: SlaState; personId: string; personName: string; personEmail: string | null;
  meetingId: string | null; meetingTitle: string | null; details: string; createdAt: string; dueAt: string; resolvedAt: string | null; resolution: string;
}
export interface DpoSummary { overdue: number; dueSoon: number; open: number; inProgress: number; closed30d: number; auditEvents24h: number }
export interface AuditRow { id: number; at: string; actor: string; actorLabel: string; action: string; resource: string; detail: Record<string, unknown> }
export interface AuditPage { items: AuditRow[]; nextBefore: number | null }
export interface AuditVerify { ok: boolean; brokenAt: number | null; count: number }

export class ApiError extends Error {
  /** `reason` = kode mesin dari engine (mis. "domain_not_allowed"); UI memetakannya ke teks yang aman. */
  constructor(public readonly status: number, message: string, public readonly reason?: string, public readonly data?: Record<string, unknown>) { super(message); }
}

export interface ReviewClient {
  readonly mode: "http" | "mock";
  me(): Promise<Me>;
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
  /** correctionNote wajib (≥10 karakter) untuk versi kedua dst.; ApiError 422 correction_note_required. */
  publish(meetingId: string, correctionNote?: string): Promise<PublishResult>;
  /** Versi terbit terakhir, atau versi tertentu. */
  minutes(meetingId: string, version?: number): Promise<Minutes>;
  minutesVersions(meetingId: string): Promise<MinutesVersion[]>;
  /** Organizer membuka lagi notulen terbit untuk koreksi; peserta tetap melihat versi terakhir sampai terbit ulang. */
  reopen(meetingId: string): Promise<MeetingDetail>;
  /** URL objek (blob) untuk potongan audio ≤60 dtk; ApiError 410 bila audio sudah dihapus. */
  audioUrl(meetingId: string, start: number, end: number): Promise<string>;

  // Login
  authConfig(): Promise<AuthConfig>;
  loginPassword(email: string, password: string): Promise<Me>;
  registerStart(email: string): Promise<{ message: string }>;
  registerComplete(body: { email: string; code: string; displayName: string; password: string }): Promise<Me>;
  forgotPassword(email: string): Promise<{ message: string }>;
  resetPassword(body: { email: string; code: string; password: string }): Promise<void>;
  /** Mengakhiri sesi; mengembalikan URL logout IdP (bila ada) untuk dinavigasi. */
  logout(): Promise<string | null>;
  /** Status sesi tanpa memperpanjangnya. ApiError 401: reason "session_expired" atau "no_session" (mode token PoC). */
  sessionStatus(): Promise<SessionStatus>;
  /** "Tetap masuk": atur ulang batas idle. */
  extendSession(): Promise<SessionStatus>;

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
  /** Wizard sidik suara: rekaman membaca + sampel hening. ApiError.reason = alasan kualitas (mis. "too_noisy"). */
  enrollVoiceprint(audio: Blob, ambient: Blob, noticeVersion: string): Promise<EnrollResult>;

  // Konsol Admin (peran admin)
  adminUsers(q?: string): Promise<AdminUser[]>;
  adminCreateUser(body: { displayName: string; email: string }): Promise<AdminUser>;
  adminPatchUser(id: string, body: { active?: boolean; displayName?: string }): Promise<AdminUser>;
  adminSetRoles(id: string, roles: Role[]): Promise<AdminUser>;
  adminRevokeSessions(id: string): Promise<{ revoked: number }>;
  adminSettings(): Promise<AdminSettings>;
  adminAddDomain(domain: string): Promise<{ domains: string[] }>;
  adminRemoveDomain(domain: string): Promise<{ domains: string[] }>;
  adminSetRegistration(policy: RegistrationPolicy): Promise<{ registration: RegistrationPolicy }>;
  adminRooms(): Promise<Room[]>;
  adminDevices(): Promise<DeviceInfo[]>;
  adminPairDevice(body: { roomId: string; label: string }): Promise<{ device: DeviceInfo; token: string }>;
  adminRevokeDevice(id: string): Promise<DeviceInfo>;
  adminGlossary(): Promise<GlossaryItem[]>;
  adminAddGlossary(body: { canonical: string; variants: string[]; lang: string; type?: string }): Promise<GlossaryItem>;
  adminDeleteGlossary(id: number): Promise<void>;
  adminRetention(): Promise<RetentionInfo>;

  // Konsol DPO (peran dpo)
  dpoSummary(): Promise<DpoSummary>;
  dpoRequests(status: "active" | "closed" | "all"): Promise<DsrItem[]>;
  dpoUpdateRequest(id: string, body: { status: "in_progress" | "done" | "rejected"; resolution?: string }): Promise<DsrItem>;
  dpoAudit(f: { action?: string; q?: string; before?: number | null; limit?: number }): Promise<AuditPage>;
  dpoAuditActions(): Promise<string[]>;
  dpoAuditVerify(): Promise<AuditVerify>;
}
