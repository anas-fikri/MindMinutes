import type { Candidate, Segment } from "../api/types";

/**
 * Review queue (UX §4.6): hanya yang perlu dicek, diurutkan berdasar DAMPAK.
 * 1 tugas tanpa PIC pasti → 2 kandidat keputusan → 3 pembicara tidak dikenal → 4 saran nama → 5 ucapan berisiko.
 * Logika murni (tanpa AI); server tetap otoritas akhir lewat publish-check.
 */
export type QueueKind = "action_owner" | "decision" | "unknown_speaker" | "name_suggestion" | "risky_segment";

export interface QueueItem {
  key: string;
  kind: QueueKind;
  /** id kandidat, id cluster, atau id segmen */
  targetId: string;
  segmentId: string | null;
  title: string;
  detail: string;
}

const ORDER: QueueKind[] = ["action_owner", "decision", "unknown_speaker", "name_suggestion", "risky_segment"];

export function computeQueue(segments: Segment[], candidates: Candidate[]): QueueItem[] {
  const items: QueueItem[] = [];
  const firstSeg = (ids: string[]) => ids[0] ?? null;

  for (const c of candidates) {
    if (c.kind === "action" && c.status !== "dismissed" && (c.status !== "confirmed" || !c.ownerParticipantId)) {
      items.push({ key: `a:${c.id}`, kind: "action_owner", targetId: c.id, segmentId: firstSeg(c.segmentIds),
        title: c.ownerName ? `Konfirmasi PIC: ${c.ownerName}` : "Tugas tanpa PIC", detail: c.quote });
    }
    if (c.kind === "decision" && c.status === "suggested") {
      items.push({ key: `d:${c.id}`, kind: "decision", targetId: c.id, segmentId: firstSeg(c.segmentIds),
        title: c.origin === "bookmark" ? "Keputusan ditandai" : "Kandidat keputusan (aturan)", detail: c.quote });
    }
  }
  const byCluster = new Map<string, Segment[]>();
  segments.forEach((s) => byCluster.set(s.clusterId, [...(byCluster.get(s.clusterId) ?? []), s]));
  for (const [cluster, segs] of byCluster) {
    const first = segs[0]!;
    if (first.identitySource === "unknown") {
      items.push({ key: `u:${cluster}`, kind: "unknown_speaker", targetId: cluster, segmentId: first.id,
        title: `${first.displayName} belum dikenali`, detail: `${segs.length} ucapan · beri nama sekali untuk semua` });
    } else if (first.identitySource === "name_mention") {
      items.push({ key: `n:${cluster}`, kind: "name_suggestion", targetId: cluster, segmentId: first.id,
        title: `Saran nama: ${first.displayName}`, detail: `${segs.length} ucapan · dari sebutan nama sebelum gilirannya` });
    }
  }
  for (const s of segments) {
    if (s.identitySource !== "voiceprint" && s.identitySource !== "manual") continue;
    const reasons = [s.overlap && "bicara bersamaan", s.confidence !== null && s.confidence < 0.75 && "keyakinan nama sedang",
      s.flags.includes("isolated_short_phrase") && "frasa pendek terisolasi", s.flags.includes("not_me_reported") && "dilaporkan “bukan saya”"]
      .filter(Boolean) as string[];
    if (s.needsReview && reasons.length) {
      items.push({ key: `r:${s.id}`, kind: "risky_segment", targetId: s.id, segmentId: s.id, title: `Cek atribusi: ${s.displayName}`, detail: reasons.join(" · ") });
    }
  }
  return items.sort((a, b) => ORDER.indexOf(a.kind) - ORDER.indexOf(b.kind));
}

export function formatTime(sec: number): string {
  const s = Math.floor(sec);
  return `${String(Math.floor(s / 3600)).padStart(2, "0")}:${String(Math.floor((s % 3600) / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

export function formatDate(isoDate: string | null): string {
  if (!isoDate) return "—";
  const d = new Date(`${isoDate.slice(0, 10)}T00:00:00`);
  return d.toLocaleDateString("id-ID", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
}
