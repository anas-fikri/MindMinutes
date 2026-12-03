import { describe, expect, it } from "vitest";
import { MockReviewClient } from "../../src/api/mock";
import { computeQueue, formatTime } from "../../src/review/queue";

describe("computeQueue (logika murni, tanpa AI)", () => {
  it("urut berdasar dampak: tugas → keputusan → pembicara tak dikenal → saran nama → ucapan berisiko", async () => {
    const c = new MockReviewClient(0);
    const q = computeQueue(await c.transcript(), await c.candidates());
    const kinds = q.map((i) => i.kind);
    expect(kinds).toEqual([...kinds].sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b)));
    expect(kinds.slice(0, 2)).toEqual(["action_owner", "action_owner"]);
    expect(q.filter((i) => i.kind === "decision").map((i) => i.targetId)).toEqual(["c2", "c4", "c5"]);
    expect(q.find((i) => i.kind === "unknown_speaker")?.targetId).toBe("spk_3");
    expect(q.find((i) => i.kind === "name_suggestion")?.targetId).toBe("spk_1");
    // s3: bicara bersamaan + keyakinan sedang; s6: keyakinan 0.74 (< 0.75)
    expect(q.filter((i) => i.kind === "risky_segment").map((i) => i.targetId)).toEqual(["s3", "s6"]);
  });

  it("item hilang dari antrean setelah ditangani", async () => {
    const c = new MockReviewClient(0);
    await c.patchCandidate("c1", { status: "confirmed" });
    await c.patchCandidate("c4", { status: "dismissed" });
    await c.setClusterIdentity("m", "spk_3", { participantId: "p-tamu" });
    const q = computeQueue(await c.transcript(), await c.candidates());
    expect(q.map((i) => i.key)).not.toContain("a:c1");
    expect(q.map((i) => i.key)).not.toContain("d:c4");
    expect(q.some((i) => i.kind === "unknown_speaker")).toBe(false);
  });

  it("tugas terkonfirmasi tanpa PIC tetap masuk antrean", () => {
    const q = computeQueue([], [{ id: "x", kind: "action", quote: "q", segmentIds: [], matchedRules: [], score: 0, origin: "manual", status: "confirmed",
      ownerName: null, ownerSource: null, ownerParticipantId: null, dueDate: null }]);
    expect(q.map((i) => i.kind)).toEqual(["action_owner"]);
  });

  it("formatTime", () => { expect(formatTime(3725.9)).toBe("01:02:05"); });
});

const ORDER = ["action_owner", "decision", "unknown_speaker", "name_suggestion", "risky_segment"];

describe("MockReviewClient menegakkan aturan server", () => {
  it("tolak konfirmasi tugas tanpa PIC, tolak PIC yang bukan peserta, kunci draf setelah terbit", async () => {
    const c = new MockReviewClient(0);
    await c.patchCandidate("c1", { clearOwner: true });
    await expect(c.patchCandidate("c1", { status: "confirmed" })).rejects.toMatchObject({ status: 422 });
    await expect(c.patchCandidate("c1", { ownerParticipantId: "p-orang-luar" })).rejects.toMatchObject({ status: 422 });
    expect((await c.publish("m-ops-kemarin")).ok).toBe(false);
    await c.patchCandidate("c1", { ownerParticipantId: "p-andi", status: "confirmed" });
    await c.patchCandidate("c3", { status: "confirmed" });
    for (const id of ["c2", "c5"]) await c.patchCandidate(id, { status: "confirmed" });
    await c.patchCandidate("c4", { status: "dismissed" });
    const r = await c.publish("m-ops-kemarin");
    expect(r.ok).toBe(true);
    if (r.ok) expect(r.minutes.snapshot.actions.map((a) => a.owner)).toEqual(["Andi Pratama", "Budi Santoso"]);
    await expect(c.patchSegment("s1", "x")).rejects.toMatchObject({ status: 409 });
  });

  it("keputusan terkonfirmasi dari pembicara tak dikenal memblokir terbit", async () => {
    const c = new MockReviewClient(0);
    await c.patchCandidate("c4", { status: "confirmed" });
    const k = await c.publishCheck();
    expect(k.checks.find((x) => x.id === "no_unknown_source")?.ok).toBe(false);
  });
});
