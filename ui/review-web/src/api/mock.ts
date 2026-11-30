import { ApiError, type Candidate, type CandidatePatch, type Check, type MeetingDetail, type Minutes, type PublishResult, type ReviewClient, type Segment } from "./types";

/**
 * Engine tiruan untuk pengembangan & demo. Data fiktif, sama dengan `mm-engine seed-demo --review-sample`.
 * Menerapkan aturan server yang sama: PIC wajib sebelum konfirmasi, cek terbit, draf terkunci setelah terbit.
 */
const day = (offset: number, h = 9) => { const d = new Date(); d.setDate(d.getDate() + offset); d.setHours(h, 0, 0, 0); return d; };
const iso = (d: Date) => d.toISOString().slice(0, 10);

export class MockReviewClient implements ReviewClient {
  readonly mode = "mock" as const;
  private meeting: MeetingDetail;
  private segs: Segment[];
  private cands: Candidate[];
  private moms = new Map<string, Minutes>();
  private n = 0;

  constructor(private readonly latency = 80) {
    const P = (id: string, name: string, personId: string | null, kind: "employee" | "guest" = "employee") => ({ id, displayName: name, personId, kind });
    this.meeting = {
      id: "m-ops-kemarin", title: "Rapat Operasional Hub Surabaya (kemarin)", startsAt: day(-1).toISOString(), roomName: "Ruang Merapi · Lt. 3",
      status: "ready_for_review", mode: "recorded", sensitivity: "normal", aiUsage: "default", retentionDaysAudio: 30,
      agenda: "- Volume linehaul\n- Armada tambahan\n- POD pending Rungkut", reviewNotes: "", audioAvailable: true,
      participants: [P("p-rina", "Rina Wulandari", "u-rina"), P("p-budi", "Budi Santoso", "u-budi"), P("p-andi", "Andi Pratama", "u-andi"),
        P("p-sari", "Sari Dewi", "u-sari"), P("p-tamu", "Tamu 1 (vendor armada)", null, "guest")],
    };
    const S = (id: string, clusterId: string, start: number, end: number, text: string, displayName: string, identitySource: Segment["identitySource"],
      confidence: number | null, extra: Partial<Segment> = {}): Segment =>
      ({ id, clusterId, start, end, text, displayName, identitySource, confidence, overlap: false, needsReview: false, flags: [], corrections: [], ...extra });
    this.segs = [
      S("s1", "spk_0", 0.5, 6.5, "Untuk minggu ini volume linehaul Surabaya naik dua belas persen. Pak Andi, silakan update soal armada.", "Rina Wulandari", "voiceprint", 0.82,
        { corrections: [{ from: "lain hol", to: "linehaul", rule: "variant" }], flags: ["glossary_fixed"] }),
      S("s2", "spk_1", 7, 13, "Oke, kita sepakat tambah dua truk mulai Senin. Nanti saya follow up ke vendor, deadline-nya Jumat ya.", "Andi Pratama", "name_mention", null,
        { needsReview: true, corrections: [{ from: "folo ap", to: "follow up", rule: "variant" }], flags: ["glossary_fixed"] }),
      S("s3", "spk_2", 13.5, 17, "Iya, POD yang pending di Rungkut juga perlu dicek.", "Budi Santoso", "voiceprint", 0.68, { overlap: true, needsReview: true }),
      S("s4", "spk_0", 17.5, 23, "Pak Budi, tolong cek empat belas POD pending di Rungkut besok, laporkan di grup.", "Rina Wulandari", "voiceprint", 0.85),
      S("s5", "spk_3", 23.5, 26.5, "Setuju.", "Pembicara 1", "unknown", null, { needsReview: true, flags: ["isolated_short_phrase"] }),
      S("s6", "spk_2", 27, 30, "Siap, besok pagi saya kirim laporannya.", "Budi Santoso", "voiceprint", 0.74, { needsReview: true }),
      S("s7", "spk_0", 30.5, 37, "Oke, final ya. Biaya tambahan armada maksimal dua puluh lima juta per bulan.", "Rina Wulandari", "voiceprint", 0.8),
    ];
    const fri = new Date(day(-1)); fri.setDate(fri.getDate() + ((5 - fri.getDay() + 7) % 7 || 7));
    const C = (id: string, kind: Candidate["kind"], quote: string, segmentIds: string[], origin: Candidate["origin"], matchedRules: string[], extra: Partial<Candidate> = {}): Candidate =>
      ({ id, kind, quote, segmentIds, origin, matchedRules, score: 0, status: "suggested", ownerName: null, ownerSource: null, ownerParticipantId: null, dueDate: null, ...extra });
    this.cands = [
      C("c1", "action", this.segs[1]!.text, ["s2"], "rule", ["komitmen: 'Nanti saya'", "penanda tugas: 'follow up'", "tenggat: 'jumat'"],
        { ownerName: "Andi Pratama", ownerSource: "speaker", ownerParticipantId: "p-andi", dueDate: iso(fri), score: 5 }),
      C("c2", "decision", this.segs[1]!.text, ["s2"], "bookmark", ["leksikon: 'sepakat'", "ditandai: Keputusan"], { score: 3 }),
      C("c3", "action", this.segs[3]!.text, ["s4"], "rule", ["permintaan: 'tolong'", "penanda tugas: 'cek'", "tenggat: 'besok'"],
        { ownerName: "Budi Santoso", ownerSource: "mentioned", ownerParticipantId: "p-budi", dueDate: iso(day(0)), score: 5 }),
      C("c4", "decision", "Setuju.", ["s5"], "rule", ["leksikon: 'Setuju'"], { score: 1 }),
      C("c5", "decision", this.segs[6]!.text, ["s7"], "rule", ["leksikon: 'final'"], { score: 1 }),
    ];
    const sla = day(-7, 13).toISOString();
    this.moms.set("m-sla-lalu", {
      id: "mom-sla-1", version: 1, publishedAt: day(-6, 10).toISOString(),
      snapshot: {
        meetingId: "m-sla-lalu", title: "Review SLA Pengiriman (minggu lalu)", startsAt: sla, roomName: "Ruang Merapi · Lt. 3", mode: "manual_notes", aiUsage: "manual",
        participants: ["Rina Wulandari", "Budi Santoso", "Sari Dewi"], agenda: ["SLA same-day Surabaya", "Keluhan pelanggan korporat"],
        decisions: [{ text: "Target SLA same-day Surabaya tetap 95% untuk bulan depan." }],
        actions: [{ text: "Kirim rekap keterlambatan per kurir ke tim ops.", owner: "Sari Dewi", due: iso(day(-3)) }],
        notes: "", publishedBy: "Rina Wulandari", publishedAt: day(-6, 10).toISOString(),
      },
    });
  }

  private ok<T>(v: T): Promise<T> { return new Promise((r) => setTimeout(() => r(structuredClone(v)), this.latency)); }
  private editable() { if (this.meeting.status !== "ready_for_review") throw new ApiError(409, "rapat sudah terbit: tidak bisa diedit"); }
  private part(id: string) {
    const p = this.meeting.participants.find((x) => x.id === id);
    if (!p) throw new ApiError(422, "PIC harus peserta yang hadir di rapat ini");
    return p;
  }

  checks(): Check[] {
    const actions = this.cands.filter((c) => c.kind === "action" && c.status !== "dismissed");
    const badA = actions.filter((c) => c.status !== "confirmed" || !c.ownerParticipantId);
    const openD = this.cands.filter((c) => c.kind === "decision" && c.status === "suggested");
    const unk = this.cands.filter((c) => c.status === "confirmed" && c.segmentIds.some((id) => this.segs.find((s) => s.id === id)?.identitySource === "unknown"));
    return [
      { id: "actions_owned", label: `Semua tugas punya PIC terkonfirmasi (${actions.length - badA.length}/${actions.length})`, ok: !badA.length, required: true, count: badA.length },
      { id: "decisions_decided", label: "Semua kandidat keputusan sudah dikonfirmasi atau diabaikan", ok: !openD.length, required: true, count: openD.length },
      { id: "no_unknown_source", label: "Tidak ada keputusan/tugas yang disampaikan “Pembicara tidak dikenal”", ok: !unk.length, required: true, count: unk.length },
      { id: "recipients", label: `Penerima: ${this.meeting.participants.length} peserta hadir`, ok: true, required: true, count: this.meeting.participants.length },
    ];
  }

  me() { return this.ok({ personId: "u-rina", displayName: "Rina Wulandari" }); }
  listMeetings() {
    const pending = this.meeting.status === "ready_for_review" ? this.checks().filter((c) => !c.ok && c.id !== "recipients").reduce((a, c) => a + c.count, 0) : 0;
    return this.ok([
      { id: this.meeting.id, title: this.meeting.title, startsAt: this.meeting.startsAt, roomName: this.meeting.roomName, status: this.meeting.status, mode: this.meeting.mode, pendingItems: pending },
      { id: "m-sla-lalu", title: "Review SLA Pengiriman (minggu lalu)", startsAt: day(-7, 13).toISOString(), roomName: "Ruang Merapi · Lt. 3", status: "published" as const, mode: "manual_notes", pendingItems: 0 },
    ]);
  }
  getMeeting() { return this.ok(this.meeting); }
  transcript() { return this.ok(this.segs); }
  candidates() { return this.ok(this.cands); }

  async patchCandidate(cid: string, patch: CandidatePatch) {
    this.editable();
    const c = this.cands.find((x) => x.id === cid);
    if (!c) throw new ApiError(404, "kandidat tidak ada");
    if (patch.quote !== undefined) c.quote = patch.quote;
    if (patch.clearOwner) { c.ownerParticipantId = c.ownerName = c.ownerSource = null; }
    else if (patch.ownerParticipantId) { const p = this.part(patch.ownerParticipantId); c.ownerParticipantId = p.id; c.ownerName = p.displayName; c.ownerSource = "manual"; }
    if (patch.clearDue) c.dueDate = null; else if (patch.dueDate) c.dueDate = patch.dueDate;
    if (patch.status) {
      if (patch.status === "confirmed" && c.kind === "action" && !c.ownerParticipantId) throw new ApiError(422, "tugas wajib punya PIC sebelum dikonfirmasi");
      c.status = patch.status;
    }
    return this.ok(c);
  }

  async createCandidate(_mid: string, body: { kind: "decision" | "action"; quote: string; ownerParticipantId?: string; dueDate?: string }) {
    this.editable();
    const c: Candidate = { id: `c-new-${++this.n}`, kind: body.kind, quote: body.quote, segmentIds: [], origin: "manual", matchedRules: ["ditambahkan notulis"], score: 0,
      status: "suggested", ownerName: null, ownerSource: null, ownerParticipantId: null, dueDate: body.dueDate ?? null };
    if (body.ownerParticipantId) { const p = this.part(body.ownerParticipantId); c.ownerParticipantId = p.id; c.ownerName = p.displayName; c.ownerSource = "manual"; }
    this.cands.push(c);
    return this.ok(c);
  }

  async setClusterIdentity(_mid: string, cluster: string, body: { participantId?: string; displayName?: string }) {
    this.editable();
    const name = body.participantId ? this.part(body.participantId).displayName : body.displayName?.trim();
    if (!name) throw new ApiError(422, "nama wajib diisi");
    const segs = this.segs.filter((s) => s.clusterId === cluster);
    segs.forEach((s) => { s.displayName = name; s.identitySource = "manual"; s.confidence = null; s.needsReview = s.overlap; });
    return this.ok(segs);
  }

  async patchSegment(sid: string, text: string) {
    this.editable();
    const s = this.segs.find((x) => x.id === sid)!;
    s.corrections = [...s.corrections, { from: s.text, to: text, rule: "manual" }];
    s.text = text;
    return this.ok(s);
  }

  async putNotes(_mid: string, notes: string) { this.editable(); this.meeting.reviewNotes = notes; return this.ok(undefined); }
  publishCheck() { const checks = this.checks(); return this.ok({ ok: checks.every((c) => c.ok || !c.required), checks }); }

  publish(): Promise<PublishResult> {
    const checks = this.checks();
    if (!checks.every((c) => c.ok || !c.required)) return this.ok({ ok: false as const, checks });
    const conf = this.cands.filter((c) => c.status === "confirmed");
    const mom: Minutes = {
      id: "mom-1", version: 1, publishedAt: new Date().toISOString(),
      snapshot: {
        meetingId: this.meeting.id, title: this.meeting.title, startsAt: this.meeting.startsAt, roomName: this.meeting.roomName, mode: this.meeting.mode,
        aiUsage: this.meeting.aiUsage, participants: this.meeting.participants.map((p) => p.displayName),
        agenda: this.meeting.agenda.split("\n").map((l) => l.replace(/^[-•]\s*/, "").trim()).filter(Boolean),
        decisions: conf.filter((c) => c.kind === "decision").map((c) => ({ text: c.quote })),
        actions: conf.filter((c) => c.kind === "action").map((c) => ({ text: c.quote, owner: c.ownerName, due: c.dueDate })),
        notes: this.meeting.reviewNotes, publishedBy: "Rina Wulandari", publishedAt: new Date().toISOString(),
      },
    };
    this.moms.set(this.meeting.id, mom);
    this.meeting.status = "published";
    return this.ok({ ok: true as const, minutes: mom });
  }

  async minutes(mid: string) { const m = this.moms.get(mid); if (!m) throw new ApiError(404, "notulen belum terbit"); return this.ok(m); }

  async audioUrl(_mid: string, start: number, end: number) {
    // Nada sintetis sebagai pengganti audio (mode demo)
    const sr = 8000, n = Math.round((end - start) * sr);
    const buf = new ArrayBuffer(44 + n * 2), v = new DataView(buf);
    const w = (o: number, s: string) => [...s].forEach((ch, i) => v.setUint8(o + i, ch.charCodeAt(0)));
    w(0, "RIFF"); v.setUint32(4, 36 + n * 2, true); w(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
    v.setUint32(24, sr, true); v.setUint32(28, sr * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, "data"); v.setUint32(40, n * 2, true);
    for (let i = 0; i < n; i++) v.setInt16(44 + i * 2, Math.round(0.15 * 32767 * Math.sin((2 * Math.PI * 330 * i) / sr)), true);
    return URL.createObjectURL(new Blob([buf], { type: "audio/wav" }));
  }
}
