import { describe, expect, it } from "vitest";
import { canRecord, consentSummary, elapsedMs, initialState, reducer, type RecorderState } from "../../src/recorder/machine";
import type { Meeting, Participant } from "../../src/engine/types";

const p = (id: string, consent: Participant["recordingConsent"], present = true, kind: Participant["kind"] = "employee"): Participant =>
  ({ id, displayName: id, kind, present, recordingConsent: consent, voiceprintActive: false });

const meeting = (participants: Participant[]): Meeting => ({
  id: "m1", title: "Rapat", roomName: "R", startsAt: "2026-11-30T02:00:00Z", sensitivity: "normal",
  retentionDaysAudio: 30, aiUsage: "default", noticeVersion: "v1", participants,
});

const loaded = (ps: Participant[]): RecorderState => reducer(initialState, { type: "MEETING_LOADED", meeting: meeting(ps) });

describe("persetujuan (D-003)", () => {
  it("menghitung ringkasan: pending & declined sama-sama 'belum'", () => {
    const s = consentSummary([p("a", "granted"), p("b", "pending"), p("c", "declined"), p("d", "pending", false)]);
    expect(s).toEqual({ present: 3, granted: 1, notYet: 2, declined: 1 });
  });

  it("hanya boleh rekam bila semua yang HADIR setuju", () => {
    expect(canRecord([p("a", "granted"), p("b", "granted")])).toBe(true);
    expect(canRecord([p("a", "granted"), p("b", "pending")])).toBe(false);
    expect(canRecord([p("a", "granted"), p("b", "declined", false)])).toBe(true); // tidak hadir → tidak dihitung
    expect(canRecord([])).toBe(false);
  });

  it("menolak RECORDING_STARTED bila ada yang belum setuju", () => {
    const s = reducer(loaded([p("a", "granted"), p("b", "pending")]), { type: "RECORDING_STARTED", recordingId: "r1", now: 0 });
    expect(s.phase).toBe("checkin");
    expect(s.recordingId).toBeNull();
  });

  it("peserta baru tanpa persetujuan saat merekam → jeda otomatis, lanjut hanya setelah setuju", () => {
    let s = loaded([p("a", "granted")]);
    s = reducer(s, { type: "RECORDING_STARTED", recordingId: "r1", now: 1_000 });
    expect(s.phase).toBe("recording");
    s = reducer(s, { type: "PARTICIPANTS_UPDATED", participants: [p("a", "granted"), p("g", "pending", true, "guest")], now: 61_000 });
    expect(s.phase).toBe("paused");
    expect(s.pauseReason).toBe("late_joiner");
    expect(elapsedMs(s, 999_999)).toBe(60_000); // waktu berhenti saat dijeda

    s = reducer(s, { type: "RESUME", now: 70_000 });
    expect(s.phase).toBe("paused"); // masih ada yang belum setuju → ditolak

    s = reducer(s, { type: "PARTICIPANTS_UPDATED", participants: [p("a", "granted"), p("g", "granted", true, "guest")], now: 75_000 });
    s = reducer(s, { type: "RESUME", now: 80_000 });
    expect(s.phase).toBe("recording");
    expect(elapsedMs(s, 90_000)).toBe(70_000);
  });
});

describe("alur rekam", () => {
  it("jeda/lanjut manual & durasi", () => {
    let s = reducer(loaded([p("a", "granted")]), { type: "RECORDING_STARTED", recordingId: "r1", now: 0 });
    s = reducer(s, { type: "PAUSE", now: 10_000, reason: "user" });
    s = reducer(s, { type: "RESUME", now: 20_000 });
    s = reducer(s, { type: "FINISH_REQUESTED", now: 25_000 });
    expect(s.phase).toBe("finishing");
    expect(s.accumulatedMs).toBe(15_000);
    expect(reducer(s, { type: "FINISHED" }).phase).toBe("done");
  });

  it("tanda hanya diterima saat rapat berjalan, bisa diurungkan", () => {
    const b = { id: "b1", kind: "decision" as const, at: 12 };
    expect(reducer(loaded([p("a", "granted")]), { type: "BOOKMARK_ADDED", bookmark: b }).bookmarks).toHaveLength(0);
    let s = reducer(loaded([p("a", "granted")]), { type: "RECORDING_STARTED", recordingId: "r1", now: 0 });
    s = reducer(s, { type: "BOOKMARK_ADDED", bookmark: b });
    expect(s.bookmarks).toHaveLength(1);
    expect(reducer(s, { type: "BOOKMARK_REMOVED", id: "b1" }).bookmarks).toHaveLength(0);
  });

  it("Catatan Manual tersedia walau ada yang menolak, tanpa recordingId", () => {
    const s = reducer(loaded([p("a", "granted"), p("b", "declined")]), { type: "MANUAL_NOTES_STARTED", now: 0 });
    expect(s.phase).toBe("manual_notes");
    expect(s.mode).toBe("manual_notes");
    expect(s.recordingId).toBeNull();
  });
});
