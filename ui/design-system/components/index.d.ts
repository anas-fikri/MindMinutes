// MindMinutes UI — tipe props untuk implementasi React + TypeScript (D-004).
// Dokumentasi, bukan kode yang dijalankan. Data datang dari Engine API v1.

export type IdentitySource = "voiceprint" | "name_mention" | "manual" | "unknown" | "platform";
export type ConsentState = "granted" | "pending" | "declined";
export type BookmarkKind = "decision" | "action" | "important";

/** Status rekam yang selalu terlihat. */
export interface RecordingIndicatorProps {
  state: "armed" | "recording" | "paused" | "processing" | "error" | "manual";
  /** Detik sejak mulai. */
  elapsed?: number;
  size?: "md" | "lg";
}

/** Check-in persetujuan semua peserta sebelum rekam (D-003). */
export interface ConsentCheckInProps {
  participants: Array<{ id: string; name: string; kind: "employee" | "guest"; present: boolean; consent: ConsentState }>;
  channels: Array<"app" | "qr" | "verbal_recorded">;
  /** Mode ditentukan Engine: 409 bila masih ada yang belum setuju. */
  onStart: (mode: "recorded" | "manual_notes") => void;
  onAddGuest?: () => void;
}

/** Tombol Tandai Keputusan / Tugas / Penting (D-006). */
export interface MarkButtonsProps {
  onMark: (kind: BookmarkKind, atSeconds: number) => void;
  disabled?: boolean;
}

/** Layar kiosk ruang rapat (D-005). */
export interface RoomRecorderProps {
  meetingTitle: string;
  roomName: string;
  state: "checkin" | "ready" | "recording" | "paused" | "uploading" | "done" | "manual_notes";
  elapsed: number;
  consentSummary: { granted: number; total: number };
  aiUsage: AIUsageBadgeProps["variant"];
  retentionDays: number;
  qualityWarning?: "far" | "noisy" | "overlap" | null;
}

/** Nama pembicara + sumber + keyakinan. */
export interface SpeakerChipProps {
  name: string;
  source: IdentitySource;
  confidence?: "high" | "medium";
  /** 0–11 → token spk-0…spk-11; hanya untuk identitas pasti. */
  colorIndex?: number;
  onRename: () => void;
  onMerge?: () => void;
  onNotMe?: () => void;
}

/** Satu blok ucapan di transkrip. */
export interface TranscriptSegmentProps {
  speaker: SpeakerChipProps;
  start: number;
  words: Array<{ w: string; conf?: number; correctedFrom?: string }>;
  overlap?: boolean;
  needsReview?: boolean;
  bookmark?: BookmarkKind;
  onPlay: (atSeconds: number) => void;
}

/** Kandidat keputusan/tugas dari rule engine. */
export interface CandidateCardProps {
  kind: "decision" | "action";
  origin: "bookmark" | "rule" | "manual" | "local_ai";
  quote: string;
  owner?: { name: string; source: "speaker" | "mentioned" | "manual" };
  due?: { date: string; source: "parsed" | "manual" };
  /** Pola yang cocok, ditampilkan sebagai alasan. */
  matchedRules: string[];
  status: "suggested" | "confirmed" | "dismissed";
  onConfirm: () => void;
  onEdit: () => void;
  onDismiss?: () => void;
}

/** Antrean hal yang perlu dicek. */
export interface ReviewQueueProps {
  items: Array<{ id: string; kind: "owner" | "decision" | "unknown_speaker" | "name_mention" | "low_conf"; count: number; summary: string }>;
  resolved: number;
  total: number;
  onOpen: (id: string) => void;
}

/** Checklist sebelum terbit. */
export interface PublishGateProps {
  checks: Array<{ id: string; label: string; ok: boolean; required: boolean; action?: { label: string; onClick: () => void } }>;
  onPublish: () => void;
}

/** Persetujuan untuk satu tujuan. */
export interface ConsentGateProps {
  purpose: "recording" | "voiceprint" | "local_ai_summary" | "model_training";
  title: string;
  summary: string;
  details: Array<{ label: string; value: string }>;
  noticeVersion: string;
  onDecision: (granted: boolean) => void;
}

/** Badge penggunaan AI di setiap rapat. */
export interface AIUsageBadgeProps {
  variant: "default" | "local-ai" | "manual";
}

/** Badge retensi, pemrosesan, dan sidik suara. */
export interface StatusBadgesProps {
  ai: AIUsageBadgeProps["variant"];
  retentionDays?: number;
  processing?: "internal";
  voiceprintActive?: boolean;
}

// ---- v0.3: Akses, Admin & DPO (docs/ux/02 §4.17–4.24) ----

/** Masuk/daftar/lupa sandi dengan email kantor (D-009). */
export interface EmailAuthFormProps {
  mode: "login" | "register" | "reset";
  domains: string[];
  registration: "open" | "directory" | "off";
  sso: boolean;
  onModeChange: (m: EmailAuthFormProps["mode"]) => void;
}

/** Domain yang boleh daftar + kebijakan pendaftaran. */
export interface DomainPolicyProps {
  domains: string[];
  policy: "open" | "directory" | "off";
  onAdd: (domain: string) => void;
  onRemove: (domain: string) => void;
  onPolicyChange: (p: DomainPolicyProps["policy"]) => void;
}

/** Tenggat SLA hak subjek data. */
export interface SlaBadgeProps {
  dueAt: string;
  status: "open" | "in_progress" | "done" | "rejected";
  resolvedAt?: string | null;
  now?: number;
}

/** Antrean DSR untuk DPO. */
export interface DSRQueueProps {
  items: Array<{ id: string; kind: string; person: string; meetingTitle: string | null; dueAt: string; status: SlaBadgeProps["status"] }>;
  onOpen: (id: string) => void;
}

/** Log audit (hanya baca). */
export interface AuditLogTableProps {
  rows: Array<{ id: number; at: string; actor: string; action: string; resource: string; detail: Record<string, unknown> }>;
  onLoadMore?: () => void;
  onVerify: () => void;
}

/** Rahasia yang hanya ditampilkan sekali. */
export interface OneTimeSecretProps {
  secret: string;
  label: string;
  onDone: () => void;
}

/** Konfirmasi aksi permanen: ketik kata kunci. */
export interface DestructiveConfirmProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel: string;
  keyword?: string; // default "HAPUS"
  onConfirm: () => void;
  onCancel: () => void;
}
