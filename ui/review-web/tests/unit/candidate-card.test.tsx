import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import "../../src/i18n";
import { CandidateCard } from "../../src/components/CandidateCard";
import type { Candidate, ReviewParticipant } from "../../src/api/types";

const people: ReviewParticipant[] = [{ id: "p-andi", displayName: "Andi Pratama", personId: "u-andi", kind: "employee" }];
const base: Candidate = { id: "c1", kind: "action", quote: "Nanti saya follow up ke vendor.", segmentIds: ["s2"], matchedRules: ["komitmen: 'Nanti saya'"], score: 3,
  origin: "rule", status: "suggested", ownerName: null, ownerSource: null, ownerParticipantId: null, dueDate: null };

describe("CandidateCard", () => {
  it("tugas tanpa PIC tidak bisa dikonfirmasi (D-006: manusia memutuskan)", async () => {
    const onPatch = vi.fn().mockResolvedValue(undefined);
    render(<CandidateCard c={base} participants={people} focused={false} readOnly={false} onPatch={onPatch} />);
    fireEvent.click(screen.getByRole("button", { name: /Konfirmasi/ }));
    expect(onPatch).not.toHaveBeenCalled();
    expect(await screen.findByRole("alert")).toHaveTextContent("Pilih PIC dulu");
  });

  it("memilih PIC mengirim patch, lalu konfirmasi diizinkan", async () => {
    const onPatch = vi.fn().mockResolvedValue(undefined);
    const { rerender } = render(<CandidateCard c={base} participants={people} focused={false} readOnly={false} onPatch={onPatch} />);
    fireEvent.change(screen.getByRole("combobox", { name: /PIC/ }), { target: { value: "p-andi" } });
    expect(onPatch).toHaveBeenLastCalledWith({ ownerParticipantId: "p-andi" });
    rerender(<CandidateCard c={{ ...base, ownerParticipantId: "p-andi", ownerName: "Andi Pratama", ownerSource: "manual" }} participants={people} focused={false} readOnly={false} onPatch={onPatch} />);
    fireEvent.click(screen.getByRole("button", { name: /Konfirmasi/ }));
    await vi.waitFor(() => expect(onPatch).toHaveBeenLastCalledWith({ status: "confirmed" }));
  });

  it("pilih PIC lalu langsung konfirmasi (sebelum patch kembali) → satu PATCH gabungan, bukan error", async () => {
    const onPatch = vi.fn().mockResolvedValue(undefined);
    render(<CandidateCard c={base} participants={people} focused={false} readOnly={false} onPatch={onPatch} />);
    fireEvent.change(screen.getByRole("combobox", { name: /PIC/ }), { target: { value: "p-andi" } });
    fireEvent.click(screen.getByRole("button", { name: /Konfirmasi/ }));
    await vi.waitFor(() => expect(onPatch).toHaveBeenLastCalledWith({ ownerParticipantId: "p-andi", status: "confirmed" }));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("selalu menampilkan alasan aturan; mode baca-saja tanpa tombol aksi", () => {
    render(<CandidateCard c={base} participants={people} focused={false} readOnly onPatch={vi.fn()} />);
    expect(screen.getByText(/komitmen: 'Nanti saya'/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Konfirmasi/ })).toBeNull();
    expect(screen.getByRole("combobox", { name: /PIC/ })).toBeDisabled();
  });
});
