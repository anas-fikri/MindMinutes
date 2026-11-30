import type { Bookmark, Meeting, Participant } from "../engine/types";

/**
 * State machine perekam ruang rapat (reducer murni, tanpa efek samping).
 *
 * Invariant D-003: fase "recording" HANYA mungkin bila semua peserta yang hadir sudah setuju.
 * Engine tetap penegak utama (409). Reducer ini mencerminkan aturan yang sama di UI
 * supaya tombol & jeda otomatis konsisten.
 */
export type Phase = "pick" | "checkin" | "recording" | "paused" | "finishing" | "done" | "manual_notes";
export type PauseReason = "user" | "late_joiner";

export interface RecorderState {
  phase: Phase;
  mode: "recorded" | "manual_notes" | null;
  meeting: Meeting | null;
  participants: Participant[];
  recordingId: string | null;
  /** Durasi aktif sebelum segmen berjalan (ms). */
  accumulatedMs: number;
  /** Epoch ms saat segmen aktif dimulai; null bila dijeda/berhenti. */
  segmentStartedAt: number | null;
  pauseReason: PauseReason | null;
  bookmarks: Bookmark[];
  chunkCount: number;
  rejectedParticipantIds: string[];
  error: string | null;
}

export type RecorderEvent =
  | { type: "MEETING_LOADED"; meeting: Meeting }
  | { type: "PARTICIPANTS_UPDATED"; participants: Participant[]; now: number }
  | { type: "RECORDING_STARTED"; recordingId: string; now: number }
  | { type: "START_REJECTED"; participantIds: string[] }
  | { type: "PAUSE"; now: number; reason: PauseReason }
  | { type: "RESUME"; now: number }
  | { type: "MANUAL_NOTES_STARTED"; now: number }
  | { type: "BOOKMARK_ADDED"; bookmark: Bookmark }
  | { type: "BOOKMARK_REMOVED"; id: string }
  | { type: "CHUNK_CAPTURED" }
  | { type: "FINISH_REQUESTED"; now: number }
  | { type: "FINISHED" }
  | { type: "ERROR"; message: string }
  | { type: "RESET" };

export const initialState: RecorderState = {
  phase: "pick", mode: null, meeting: null, participants: [], recordingId: null,
  accumulatedMs: 0, segmentStartedAt: null, pauseReason: null, bookmarks: [], chunkCount: 0,
  rejectedParticipantIds: [], error: null,
};

export interface ConsentSummary {
  present: number;
  granted: number;
  /** pending + declined. Di layar bersama keduanya ditampilkan sama ("belum setuju") agar penolak tidak teridentifikasi. */
  notYet: number;
  declined: number;
}

export function consentSummary(participants: Participant[]): ConsentSummary {
  const present = participants.filter((p) => p.present);
  const granted = present.filter((p) => p.recordingConsent === "granted").length;
  const declined = present.filter((p) => p.recordingConsent === "declined").length;
  return { present: present.length, granted, notYet: present.length - granted, declined };
}

export function canRecord(participants: Participant[]): boolean {
  const s = consentSummary(participants);
  return s.present > 0 && s.notYet === 0;
}

export function elapsedMs(state: RecorderState, now: number): number {
  return state.accumulatedMs + (state.segmentStartedAt !== null ? Math.max(0, now - state.segmentStartedAt) : 0);
}

function stopSegment(state: RecorderState, now: number): Pick<RecorderState, "accumulatedMs" | "segmentStartedAt"> {
  return { accumulatedMs: elapsedMs(state, now), segmentStartedAt: null };
}

export function reducer(state: RecorderState, ev: RecorderEvent): RecorderState {
  switch (ev.type) {
    case "MEETING_LOADED":
      return { ...initialState, phase: "checkin", meeting: ev.meeting, participants: ev.meeting.participants };

    case "PARTICIPANTS_UPDATED": {
      const next = { ...state, participants: ev.participants, rejectedParticipantIds: [] };
      // Peserta baru/berubah saat merekam tanpa persetujuan → jeda otomatis (D-003).
      if (state.phase === "recording" && !canRecord(ev.participants)) {
        return { ...next, ...stopSegment(state, ev.now), phase: "paused", pauseReason: "late_joiner" };
      }
      return next;
    }

    case "RECORDING_STARTED":
      if (state.phase !== "checkin" || !canRecord(state.participants)) return state;
      return { ...state, phase: "recording", mode: "recorded", recordingId: ev.recordingId, segmentStartedAt: ev.now, accumulatedMs: 0, error: null };

    case "START_REJECTED":
      return { ...state, rejectedParticipantIds: ev.participantIds };

    case "PAUSE":
      if (state.phase !== "recording") return state;
      return { ...state, ...stopSegment(state, ev.now), phase: "paused", pauseReason: ev.reason };

    case "RESUME":
      if (state.phase !== "paused" || !canRecord(state.participants)) return state;
      return { ...state, phase: "recording", pauseReason: null, segmentStartedAt: ev.now };

    case "MANUAL_NOTES_STARTED":
      if (state.phase !== "checkin") return state;
      return { ...state, phase: "manual_notes", mode: "manual_notes", segmentStartedAt: ev.now, accumulatedMs: 0 };

    case "BOOKMARK_ADDED":
      if (!["recording", "paused", "manual_notes"].includes(state.phase)) return state;
      return { ...state, bookmarks: [...state.bookmarks, ev.bookmark] };

    case "BOOKMARK_REMOVED":
      return { ...state, bookmarks: state.bookmarks.filter((b) => b.id !== ev.id) };

    case "CHUNK_CAPTURED":
      return { ...state, chunkCount: state.chunkCount + 1 };

    case "FINISH_REQUESTED":
      if (!["recording", "paused", "manual_notes"].includes(state.phase)) return state;
      return { ...state, ...stopSegment(state, ev.now), phase: "finishing", pauseReason: null };

    case "FINISHED":
      return state.phase === "finishing" ? { ...state, phase: "done" } : state;

    case "ERROR":
      return { ...state, error: ev.message };

    case "RESET":
      return initialState;
  }
}
