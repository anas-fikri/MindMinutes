import { describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import "../../src/i18n";
import { ConsentCheckIn } from "../../src/components/ConsentCheckIn";
import { MockEngine } from "../../src/engine/mock";
import type { Participant } from "../../src/engine/types";

const p = (id: string, displayName: string, consent: Participant["recordingConsent"]): Participant =>
  ({ id, displayName, kind: "employee", present: true, recordingConsent: consent, voiceprintActive: false });

describe("ConsentCheckIn", () => {
  it("di layar bersama, peserta yang menolak tampil sama dengan yang belum setuju (privasi)", () => {
    render(<ConsentCheckIn onToggleAttendance={vi.fn()} participants={[p("a", "Rina", "granted"), p("b", "Dewi", "declined"), p("c", "Yudi", "pending")]} />);
    const rows = screen.getAllByRole("listitem");
    expect(within(rows[1]!).getByText("Belum setuju")).toBeInTheDocument();
    expect(within(rows[2]!).getByText("Belum setuju")).toBeInTheDocument();
    expect(screen.queryByText(/menolak|tidak setuju/i)).not.toBeInTheDocument();
    expect(screen.getByTestId("consent-summary")).toHaveTextContent("1 dari 3 setuju · 2 belum");
  });
});

describe("MockEngine meniru penegakan engine", () => {
  it("menolak rekam (consent_missing) sampai tamu setuju lewat persetujuan lisan", async () => {
    const e = new MockEngine(0);
    const r1 = await e.startRecording("m-ops");
    expect(r1).toEqual({ ok: false, reason: "consent_missing", participantIds: ["g-1"] });
    await e.submitVerbalConsent("m-ops", ["g-1"], new Blob(["klip"]));
    const r2 = await e.startRecording("m-ops");
    expect(r2.ok).toBe(true);
    expect(e.verbalClips).toHaveLength(1);
  });

  it("peserta yang tidak hadir tidak menghalangi rekaman", async () => {
    const e = new MockEngine(0);
    await e.setAttendance("m-ops", "g-1", false);
    expect((await e.startRecording("m-ops")).ok).toBe(true);
  });
});
