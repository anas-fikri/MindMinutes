import {
  ApiError, type AccessEvent, type AdminUser, type AuditRow, type Candidate, type CandidatePatch, type Check, type ConsentItem, type ConsentPurpose,
  type DataRequest, type DataRequestKind, type DeviceInfo, type DsrItem, type GlossaryItem, type Me, type MeetingDetail, type Minutes,
  type PrivacyOverview, type PublishResult, type RegistrationPolicy, type ReviewClient, type Role, type Segment, type SlaState, type StandingState,
  type VoiceprintStatus, SESSION_EXPIRED_EVENT, type SessionStatus,
} from "./types";

/** Batas sesi sama dengan default engine (MM_SESSION_IDLE_MINUTES=60, MM_SESSION_MAX_HOURS=10). */
const IDLE_MS = 60 * 60_000;
const ABS_MS = 10 * 3600_000;

/** Kode verifikasi tetap di mode demo (tidak ada email sungguhan). */
export const DEMO_CODE = "123456";
const hoursFromNow = (h: number) => new Date(Date.now() + h * 3600_000).toISOString();
function slaOf(d: { status: string; dueAt: string }): SlaState {
  if (d.status === "done" || d.status === "rejected") return "done";
  const left = new Date(d.dueAt).getTime() - Date.now();
  return left < 0 ? "overdue" : left <= 24 * 3600_000 ? "soon" : "ok";
}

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
  private moms = new Map<string, Minutes[]>(); // terbaru di depan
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
    this.moms.set("m-sla-lalu", [{
      id: "mom-sla-1", version: 1, publishedAt: day(-6, 10).toISOString(),
      snapshot: {
        meetingId: "m-sla-lalu", title: "Review SLA Pengiriman (minggu lalu)", startsAt: sla, roomName: "Ruang Merapi · Lt. 3", mode: "manual_notes", aiUsage: "manual",
        participants: ["Rina Wulandari", "Budi Santoso", "Sari Dewi"], agenda: ["SLA same-day Surabaya", "Keluhan pelanggan korporat"],
        decisions: [{ text: "Target SLA same-day Surabaya tetap 95% untuk bulan depan." }],
        actions: [{ text: "Kirim rekap keterlambatan per kurir ke tim ops.", owner: "Sari Dewi", due: iso(day(-3)) }],
        notes: "", publishedBy: "Rina Wulandari", publishedAt: day(-6, 10).toISOString(),
      },
    }]);
  }

  private ok<T>(v: T): Promise<T> {
    if (this.user && !this.sessionAlive()) {
      this.user = null;
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
      return Promise.reject(new ApiError(401, "perlu login", "session_expired"));
    }
    if (this.user) this.lastSeen = Date.now(); // setiap request memperpanjang idle, seperti engine
    return new Promise((r) => setTimeout(() => r(structuredClone(v)), this.latency));
  }
  private sessionStart = Date.now();
  private lastSeen = Date.now();
  private startSession() { this.sessionStart = this.lastSeen = Date.now(); }
  private sessionAlive() { const now = Date.now(); return now - this.lastSeen <= IDLE_MS && now - this.sessionStart < ABS_MS; }
  private status(): Promise<SessionStatus> {
    if (!this.user) return Promise.reject(new ApiError(401, "no_session", "no_session"));
    if (!this.sessionAlive()) { this.user = null; return Promise.reject(new ApiError(401, "session_expired", "session_expired")); }
    const now = Date.now(), idle = this.lastSeen + IDLE_MS, abs = this.sessionStart + ABS_MS;
    const s: SessionStatus = { idleExpiresAt: new Date(idle).toISOString(), absoluteExpiresAt: new Date(abs).toISOString(), idleMinutes: IDLE_MS / 60_000,
      idleRemainingS: Math.max(0, Math.floor((idle - now) / 1000)), absoluteRemainingS: Math.max(0, Math.floor((abs - now) / 1000)) };
    return new Promise((r) => setTimeout(() => r(s), this.latency));
  }
  sessionStatus() { return this.status(); }
  extendSession() { if (this.user && this.sessionAlive()) this.lastSeen = Date.now(); return this.status(); }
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

  me() {
    if (!this.user) return Promise.reject(new ApiError(401, "perlu login"));
    return this.ok(this.user);
  }
  listMeetings() {
    const pending = this.meeting.status === "ready_for_review" ? this.checks().filter((c) => !c.ok && c.id !== "recipients").reduce((a, c) => a + c.count, 0) : 0;
    return this.ok([
      { id: this.meeting.id, title: this.meeting.title, startsAt: this.meeting.startsAt, roomName: this.meeting.roomName, status: this.meeting.status, mode: this.meeting.mode, pendingItems: pending },
      { id: "m-sla-lalu", title: "Review SLA Pengiriman (minggu lalu)", startsAt: day(-7, 13).toISOString(), roomName: "Ruang Merapi · Lt. 3", status: "published" as const, mode: "manual_notes", pendingItems: 0 },
    ]);
  }
  getMeeting() { return this.ok({ ...this.meeting, publishedVersion: this.moms.get(this.meeting.id)?.[0]?.version ?? null }); }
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

  publish(_mid: string, correctionNote?: string): Promise<PublishResult> {
    this.editable();
    const previous = this.moms.get(this.meeting.id)?.[0];
    const note = (correctionNote ?? "").trim();
    if (previous && note.length < 10) return Promise.reject(new ApiError(422, "catatan koreksi wajib (min. 10 karakter)", "correction_note_required"));
    if ((correctionNote ?? "").length > 500) return Promise.reject(new ApiError(422, "catatan koreksi maks. 500 karakter"));
    const checks = this.checks();
    if (!checks.every((c) => c.ok || !c.required)) return this.ok({ ok: false as const, checks });
    const conf = this.cands.filter((c) => c.status === "confirmed");
    const version = (previous?.version ?? 0) + 1;
    const mom: Minutes = {
      id: `mom-${version}`, version, publishedAt: new Date().toISOString(),
      snapshot: {
        meetingId: this.meeting.id, title: this.meeting.title, startsAt: this.meeting.startsAt, roomName: this.meeting.roomName, mode: this.meeting.mode,
        aiUsage: this.meeting.aiUsage, participants: this.meeting.participants.map((p) => p.displayName),
        agenda: this.meeting.agenda.split("\n").map((l) => l.replace(/^[-•]\s*/, "").trim()).filter(Boolean),
        decisions: conf.filter((c) => c.kind === "decision").map((c) => ({ text: c.quote })),
        actions: conf.filter((c) => c.kind === "action").map((c) => ({ text: c.quote, owner: c.ownerName, due: c.dueDate })),
        notes: this.meeting.reviewNotes, publishedBy: "Rina Wulandari", publishedAt: new Date().toISOString(),
        ...(previous ? { correctionNote: note, previousVersion: previous.version } : {}),
      },
    };
    this.moms.set(this.meeting.id, [mom, ...(this.moms.get(this.meeting.id) ?? [])]);
    this.meeting.status = "published";
    return this.ok({ ok: true as const, minutes: mom });
  }

  async minutes(mid: string, version?: number) {
    const list = this.moms.get(mid) ?? [];
    const m = version ? list.find((x) => x.version === version) : list[0];
    if (!m) throw new ApiError(404, version ? "versi tidak ada" : "notulen belum terbit");
    // Mock hanya punya data review untuk satu rapat; rapat lain tidak bisa dibuka lagi di mode demo.
    return this.ok({ ...m, canReopen: mid === this.meeting.id && this.meeting.status === "published" });
  }
  async minutesVersions(mid: string) {
    return this.ok((this.moms.get(mid) ?? []).map((x) => ({ version: x.version, publishedAt: x.publishedAt, publishedBy: x.snapshot.publishedBy, correctionNote: x.snapshot.correctionNote ?? null })));
  }
  async reopen(mid: string) {
    if (mid !== this.meeting.id || this.meeting.status !== "published") throw new ApiError(409, "not_published", "not_published");
    this.meeting.status = "ready_for_review";
    return this.getMeeting();
  }

  async audioUrl(_mid: string, start: number, end: number) {
    // Nada sintetis sebagai pengganti audio (mode demo)
    const sr = 8000, n = Math.round((end - start) * sr);
    const buf = new ArrayBuffer(44 + n * 2), v = new DataView(buf);
    const w = (o: number, s: string) => [...s].forEach((ch, i) => v.setUint8(o + i, ch.charCodeAt(0)));
    w(0, "RIFF"); v.setUint32(4, 36 + n * 2, true); w(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
    v.setUint32(24, sr, true); v.setUint32(28, sr * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, "data"); v.setUint32(40, n * 2, true);
    for (let i = 0; i < n; i++) v.setInt16(44 + i * 2, Math.round(0.15 * 32767 * Math.sin((2 * Math.PI * 330 * i) / sr)), true);
    this.log.unshift({ at: new Date().toISOString(), actor: "Anda", action: "audio.played", meetingTitle: this.meeting.title,
      detail: { start: Math.round(start * 100) / 100, end: Math.round(end * 100) / 100 } });
    return URL.createObjectURL(new Blob([buf], { type: "audio/wav" }));
  }

  // --- Login & Privasi Saya (mode demo: pengguna = Rina) ---------------------------------------
  private me_ = "Rina Wulandari";
  private standing: Record<ConsentPurpose, StandingState> = { recording: "granted", voiceprint: "granted", local_ai_summary: "none" };
  private vp: VoiceprintStatus = (() => {
    const last = day(-1);
    const auto = new Date(last); auto.setDate(auto.getDate() + 365);
    return { enrolled: true, createdAt: day(-120).toISOString(), lastUsedAt: last.toISOString(), autoDeleteAt: auto.toISOString(), paused: false, consent: "granted",
      enrollAvailable: true, noticeVersion: "v1.2" };
  })();
  private consentLog: ConsentItem[] = [
    { id: "c-rec-m", purpose: "recording", scope: "meeting:m-ops-kemarin", meetingTitle: "Rapat Operasional Hub Surabaya (kemarin)", granted: true,
      channel: "app", noticeVersion: "v1.2", decidedAt: day(-1, 8).toISOString(), withdrawnAt: null },
    { id: "c-vp-std", purpose: "voiceprint", scope: "standing", meetingTitle: null, granted: true, channel: "app", noticeVersion: "v1.2",
      decidedAt: day(-120).toISOString(), withdrawnAt: null },
    { id: "c-rec-std", purpose: "recording", scope: "standing", meetingTitle: null, granted: true, channel: "app", noticeVersion: "v1.2",
      decidedAt: day(-200).toISOString(), withdrawnAt: null },
  ];
  private get reqs(): DataRequest[] {
    return this.dsrs.filter((d) => d.personId === "u-rina").map(({ id, kind, meetingId, meetingTitle, details, status, createdAt, dueAt, resolvedAt, resolution }) =>
      ({ id, kind, meetingId, meetingTitle, details, status, createdAt, dueAt, resolvedAt, resolution }));
  }
  private notMeCount = 0;
  private log: AccessEvent[] = [
    { at: day(-1, 11).toISOString(), actor: "Anda", action: "auth.login", meetingTitle: null, detail: { method: "oidc" } },
    { at: day(-6, 10).toISOString(), actor: "Anda", action: "minutes.published", meetingTitle: "Review SLA Pengiriman (minggu lalu)", detail: { version: 1 } },
  ];

  authConfig() { return this.ok({ oidc: false, userTokens: false, password: true, registration: this.policy, domains: [...this.domains] }); }
  logout() { this.user = null; return this.ok(null); }

  private mine(s: Segment) { return s.displayName === this.me_ && s.identitySource !== "unknown"; }
  private overview(): PrivacyOverview {
    const segs = this.segs.filter((x) => this.mine(x));
    const by: Record<string, number> = {};
    segs.forEach((x) => { by[x.identitySource] = (by[x.identitySource] ?? 0) + 1; });
    return {
      personId: "u-rina", displayName: this.me_, email: "rina@mindminutes.example", standing: { ...this.standing },
      voiceprint: { ...this.vp, consent: this.standing.voiceprint }, consents: this.consentLog,
      meetings: [
        { meetingId: this.meeting.id, title: this.meeting.title, startsAt: this.meeting.startsAt, status: this.meeting.status, role: "organizer",
          mySegments: segs.length, bySource: by, notMeReported: this.notMeCount },
        { meetingId: "m-sla-lalu", title: "Review SLA Pengiriman (minggu lalu)", startsAt: day(-7, 13).toISOString(), status: "published", role: "organizer",
          mySegments: 0, bySource: {}, notMeReported: 0 },
      ],
      requests: this.reqs, dsrSlaHours: 72,
    };
  }
  private event(action: string, detail: Record<string, unknown> = {}) { this.log.unshift({ at: new Date().toISOString(), actor: "Anda", action, meetingTitle: null, detail }); }

  privacy() { return this.ok(this.overview()); }
  mySegments(mid: string) {
    const list = mid === this.meeting.id ? this.segs.filter((x) => this.mine(x)) : [];
    return this.ok(list.map(({ id, start, end, text, identitySource, confidence }) => ({ id, start, end, text, identitySource, confidence })));
  }
  withdrawConsent(p: ConsentPurpose) {
    if (this.standing[p] === "granted") {
      this.standing[p] = "not_granted";
      const rec = this.consentLog.find((c) => c.purpose === p && c.scope === "standing" && c.granted && !c.withdrawnAt);
      if (rec) rec.withdrawnAt = new Date().toISOString();
      this.event("consent.withdrawn", { purpose: p });
    }
    if (p === "voiceprint" && this.vp.enrolled) { this.vp = { ...this.vp, enrolled: false, paused: false, createdAt: null, lastUsedAt: null, autoDeleteAt: null }; this.event("voiceprint.deleted"); }
    return this.ok(this.overview());
  }
  async grantConsent(p: ConsentPurpose) {
    if (p === "voiceprint") throw new ApiError(422, "persetujuan sidik suara hanya lewat wizard rekam suara (bukan sakelar)");
    if (this.standing[p] !== "granted") {
      this.standing[p] = "granted";
      this.consentLog.unshift({ id: `c-${++this.n}`, purpose: p, scope: "standing", meetingTitle: null, granted: true, channel: "app", noticeVersion: "v1.2",
        decidedAt: new Date().toISOString(), withdrawnAt: null });
      this.event("consent.granted", { purpose: p });
    }
    return this.ok(this.overview());
  }
  pauseVoiceprint() { if (!this.vp.paused) { this.vp.paused = true; this.event("voiceprint.paused"); } return this.ok(this.overview()); }
  resumeVoiceprint() { if (this.vp.paused) { this.vp.paused = false; this.event("voiceprint.resumed"); } return this.ok(this.overview()); }
  deleteVoiceprint() { return this.withdrawConsent("voiceprint"); }
  async notMe(sid: string) {
    const sg = this.segs.find((x) => x.id === sid);
    if (!sg) throw new ApiError(404, "segmen tidak ada");
    if (!this.mine(sg)) throw new ApiError(403, "hanya orang yang namanya tercantum");
    Object.assign(sg, { displayName: "Tidak dikenal", identitySource: "unknown", needsReview: true, confidence: null, flags: [...sg.flags, "not_me_reported"] });
    this.notMeCount++;
    await this.ok(undefined);
  }
  async createDataRequest(body: { kind: DataRequestKind; meetingId?: string; details: string }) {
    if (body.details.trim().length < 10) throw new ApiError(422, "keterangan minimal 10 karakter");
    const now = new Date(), due = new Date(now.getTime() + 72 * 3600_000);
    const r: DataRequest = { id: `dsr-${++this.n}`, kind: body.kind, meetingId: body.meetingId ?? null,
      meetingTitle: body.meetingId === this.meeting.id ? this.meeting.title : body.meetingId ? "Review SLA Pengiriman (minggu lalu)" : null,
      details: body.details.trim(), status: "open", createdAt: now.toISOString(), dueAt: due.toISOString(), resolvedAt: null, resolution: "" };
    this.dsrs.unshift({ ...r, sla: "ok", personId: "u-rina", personName: this.me_, personEmail: "rina@mindminutes.example" });
    this.event("dsr.created", { kind: body.kind });
    this.audit("dsr.created", `dsr:${r.id}`, { kind: body.kind });
    return this.ok(r);
  }
  accessLog() { return this.ok(this.log); }
  async exportData() {
    this.event("privacy.exported");
    const o = this.overview();
    const body = { format: "mindminutes.export.v1", generatedAt: new Date().toISOString(), subject: { personId: o.personId, displayName: o.displayName, email: o.email },
      standingConsents: o.standing, consents: o.consents, voiceprint: { ...o.voiceprint, note: "Vektor biometrik tidak diekspor (keamanan)." },
      meetings: [{ meetingId: this.meeting.id, title: this.meeting.title, mySegments: (await this.mySegments(this.meeting.id)) }], dataRequests: o.requests, accessLog: this.log };
    return new Blob([JSON.stringify(body, null, 2)], { type: "application/json" });
  }
  /** Mode demo: tidak ada model; rekaman diperiksa sederhana dari ukurannya lalu dibuang. */
  async enrollVoiceprint(audio: Blob, ambient: Blob, noticeVersion: string) {
    if (noticeVersion !== "v1.2") this.fail("notice_outdated", 409);
    if (ambient.size === 0) this.fail("ambient_missing", 422);
    if (audio.size < 4000) throw new ApiError(422, "too_short", "too_short", { quality: { duration_s: 3 } });
    if (this.standing.voiceprint !== "granted") {
      this.standing.voiceprint = "granted";
      this.consentLog.unshift({ id: `c-${++this.n}`, purpose: "voiceprint", scope: "standing", meetingTitle: null, granted: true, channel: "app",
        noticeVersion, decidedAt: new Date().toISOString(), withdrawnAt: null });
      this.event("consent.granted", { purpose: "voiceprint" });
    }
    const now = new Date(), auto = new Date(now); auto.setDate(auto.getDate() + 365);
    this.vp = { ...this.vp, enrolled: true, paused: false, createdAt: now.toISOString(), lastUsedAt: null, autoDeleteAt: auto.toISOString() };
    this.event("voiceprint.enrolled");
    await this.ok(undefined);
    return { overview: this.overview(), quality: { duration_s: 24, speech_s: 21.4, snr_db: 31.2, consistency: 0.88, ambient_speech_s: 0 } };
  }

  async consentReceipt(id: string) {
    const c = this.consentLog.find((x) => x.id === id);
    if (!c) throw new ApiError(404, "tanda terima tidak ditemukan");
    return new Blob([JSON.stringify({ format: "mindminutes.consent-receipt.v1", receiptId: c.id, subject: { personId: "u-rina", displayName: this.me_ }, ...c }, null, 2)],
      { type: "application/json" });
  }

  // --- Masuk/daftar email (mode demo: kode verifikasi selalu DEMO_CODE) ------------------------
  private user: Me | null = { personId: "u-rina", displayName: "Rina Wulandari", email: "rina@mindminutes.example", roles: ["admin", "dpo"] };
  private policy: RegistrationPolicy = "open";
  private domains = new Set(["mindminutes.example"]);
  private accounts = new Map<string, { pw: string; me: Me }>([
    ["rina@mindminutes.example", { pw: "kopi-tubruk-rapat-pagi", me: { personId: "u-rina", displayName: "Rina Wulandari", email: "rina@mindminutes.example", roles: ["admin", "dpo"] } }],
  ]);
  private pending = new Map<string, "register" | "reset">();
  private fail(reason: string, status = 400): never { throw new ApiError(status, reason, reason); }
  private email(raw: string) {
    const e = raw.trim().toLowerCase();
    if (!/^[^@\s]+@[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(e)) this.fail("invalid_email", 422);
    return e;
  }
  private pwCheck(pw: string, email: string) {
    if (pw.length < 10) this.fail("password_too_short", 422);
    if (["password123", "1234567890", "qwerty12345"].includes(pw.toLowerCase())) this.fail("password_too_common", 422);
    const local = email.split("@")[0]!;
    if (local.length >= 4 && pw.toLowerCase().includes(local)) this.fail("password_contains_email", 422);
  }
  private readonly sent = { message: `Jika email ini bisa dipakai, kode sudah dikirim. (Mode demo: kodenya ${DEMO_CODE}.)` };

  async loginPassword(email: string, password: string) {
    const acc = this.accounts.get(email.trim().toLowerCase());
    if (!acc || acc.pw !== password) this.fail("bad_credentials", 401);
    this.user = acc.me;
    this.startSession();
    return this.ok(acc.me);
  }
  async registerStart(raw: string) {
    const e = this.email(raw);
    if (this.policy === "off") this.fail("registration_closed", 403);
    if (!this.domains.has(e.split("@")[1]!)) this.fail("domain_not_allowed", 422);
    if (!this.accounts.has(e)) this.pending.set(e, "register");
    return this.ok(this.sent);
  }
  async registerComplete(b: { email: string; code: string; displayName: string; password: string }) {
    const e = this.email(b.email);
    this.pwCheck(b.password, e);
    if (b.code.trim() !== DEMO_CODE || this.pending.get(e) !== "register") this.fail("code_invalid");
    this.pending.delete(e);
    const me: Me = { personId: `u-${++this.n}`, displayName: b.displayName.trim(), email: e, roles: [] };
    this.accounts.set(e, { pw: b.password, me });
    this.users.push({ id: me.personId, displayName: me.displayName, email: e, active: true, roles: [], hasPassword: true, sso: false, lastLoginAt: new Date().toISOString() });
    this.user = me;
    this.startSession();
    return this.ok(me);
  }
  async forgotPassword(raw: string) {
    const e = this.email(raw);
    if (this.accounts.has(e)) this.pending.set(e, "reset");
    return this.ok(this.sent);
  }
  async resetPassword(b: { email: string; code: string; password: string }) {
    const e = this.email(b.email);
    this.pwCheck(b.password, e);
    if (b.code.trim() !== DEMO_CODE || this.pending.get(e) !== "reset") this.fail("code_invalid");
    this.pending.delete(e);
    this.accounts.get(e)!.pw = b.password;
    await this.ok(undefined);
  }

  // --- Konsol Admin ----------------------------------------------------------------------------
  private users: AdminUser[] = [
    ["u-rina", "Rina Wulandari", ["admin", "dpo"], true, -1], ["u-budi", "Budi Santoso", [], true, -2], ["u-andi", "Andi Pratama", [], false, null],
    ["u-sari", "Sari Dewi", [], true, -3], ["u-yudi", "Yudi Hartono", [], false, null], ["u-dewi", "Dewi Lestari", [], true, -10],
  ].map(([id, name, roles, pw, last]) => ({ id: id as string, displayName: name as string, email: `${(id as string).slice(2)}@mindminutes.example`, active: true,
    roles: roles as Role[], hasPassword: pw as boolean, sso: false, lastLoginAt: last === null ? null : day(last as number).toISOString() }));
  private devices: DeviceInfo[] = [{ id: "dev-merapi-1", roomId: "room-merapi-3", roomName: "Ruang Merapi · Lt. 3", label: "Tablet Merapi",
    createdAt: day(-30).toISOString(), lastSeenAt: day(-1, 9).toISOString(), revokedAt: null }];
  private glossary: GlossaryItem[] = ([["linehaul", ["lain hol", "lainhaul", "line hol"], "en"], ["follow up", ["folo ap", "follow ap", "folow up"], "en"],
    ["deadline", ["dedlain", "ded line"], "en"], ["manifest", ["manifes"], "id"], ["POD", ["pi o di", "p o d"], "en"], ["AWB", ["a w b", "ei dabelyu bi"], "en"],
    ["COD", ["si o di"], "en"], ["Rungkut", [], "id"], ["Surabaya", [], "id"]] as Array<[string, string[], string]>)
    .map(([canonical, variants, lang], i) => ({ id: i + 1, canonical, variants, lang, type: "term" }));
  private userOf(id: string) { const u = this.users.find((x) => x.id === id); if (!u) this.fail("pengguna tidak ada", 404); return u; }

  adminUsers(q = "") {
    const k = q.trim().toLowerCase();
    return this.ok(this.users.filter((u) => !k || u.displayName.toLowerCase().includes(k) || (u.email ?? "").includes(k)));
  }
  async adminCreateUser(b: { displayName: string; email: string }) {
    const e = this.email(b.email);
    if (!this.domains.has(e.split("@")[1]!)) this.fail("domain_not_allowed", 422);
    if (this.users.some((u) => u.email === e)) this.fail("email_exists", 409);
    const u: AdminUser = { id: `u-${++this.n}`, displayName: b.displayName.trim(), email: e, active: true, roles: [], hasPassword: false, sso: false, lastLoginAt: null };
    this.users.push(u);
    this.audit("person.created", `person:${u.id}`);
    return this.ok(u);
  }
  async adminPatchUser(id: string, b: { active?: boolean; displayName?: string }) {
    const u = this.userOf(id);
    if (b.active === false && id === this.user?.personId) this.fail("self", 409);
    if (b.active !== undefined && b.active !== u.active) { u.active = b.active; this.audit(b.active ? "person.activated" : "person.deactivated", `person:${id}`); }
    if (b.displayName) u.displayName = b.displayName;
    return this.ok(u);
  }
  async adminSetRoles(id: string, roles: Role[]) {
    const u = this.userOf(id);
    if (u.roles.includes("admin") && !roles.includes("admin") && this.users.filter((x) => x.roles.includes("admin")).length <= 1) this.fail("last_admin", 409);
    u.roles = [...roles].sort() as Role[];
    if (id === this.user?.personId && this.user) this.user = { ...this.user, roles: u.roles };
    this.audit("role.changed", `person:${id}`, { roles: u.roles });
    return this.ok(u);
  }
  adminRevokeSessions(id: string) { this.userOf(id); this.audit("auth.sessions_revoked", `person:${id}`); return this.ok({ revoked: 1 }); }
  adminSettings() { return this.ok({ registration: this.policy, domains: [...this.domains].sort(), oidc: false, sessionIdleMinutes: 60, sessionMaxHours: 10, mail: "demo" }); }
  async adminAddDomain(raw: string) {
    const d = raw.trim().toLowerCase().replace(/^@/, "");
    if (!/^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$/.test(d)) this.fail("invalid_domain", 422);
    if (!this.domains.has(d)) { this.domains.add(d); this.audit("domain.allowed", `domain:${d}`); }
    return this.ok({ domains: [...this.domains].sort() });
  }
  async adminRemoveDomain(d: string) {
    if (!this.domains.delete(d)) this.fail("domain tidak ada", 404);
    this.audit("domain.removed", `domain:${d}`);
    return this.ok({ domains: [...this.domains].sort() });
  }
  adminSetRegistration(policy: RegistrationPolicy) { this.policy = policy; this.audit("settings.registration", "settings:registration", { policy }); return this.ok({ registration: policy }); }
  adminRooms() { return this.ok([{ id: "room-merapi-3", name: "Ruang Merapi · Lt. 3" }, { id: "room-bromo-2", name: "Ruang Bromo · Lt. 2" }]); }
  adminDevices() { return this.ok(this.devices); }
  async adminPairDevice(b: { roomId: string; label: string }) {
    const roomName = b.roomId === "room-bromo-2" ? "Ruang Bromo · Lt. 2" : "Ruang Merapi · Lt. 3";
    const d: DeviceInfo = { id: `dev-${++this.n}`, roomId: b.roomId, roomName, label: b.label, createdAt: new Date().toISOString(), lastSeenAt: null, revokedAt: null };
    this.devices.unshift(d);
    this.audit("device.paired", `device:${d.id}`, { room: b.roomId });
    const rnd = Array.from(crypto.getRandomValues(new Uint8Array(24)), (x) => x.toString(16).padStart(2, "0")).join("");
    return this.ok({ device: d, token: `mmd_demo_${rnd}` });
  }
  async adminRevokeDevice(id: string) {
    const d = this.devices.find((x) => x.id === id);
    if (!d) this.fail("perangkat tidak ada", 404);
    d.revokedAt ??= new Date().toISOString();
    this.audit("device.revoked", `device:${id}`);
    return this.ok(d);
  }
  adminGlossary() { return this.ok([...this.glossary].sort((a, b) => a.canonical.localeCompare(b.canonical))); }
  async adminAddGlossary(b: { canonical: string; variants: string[]; lang: string; type?: string }) {
    if (this.glossary.some((g) => g.canonical.toLowerCase() === b.canonical.trim().toLowerCase())) this.fail("istilah sudah ada", 409);
    const g: GlossaryItem = { id: ++this.n + 100, canonical: b.canonical.trim(), variants: [...new Set(b.variants.map((v) => v.trim().toLowerCase()).filter(Boolean))].sort(),
      lang: b.lang, type: b.type ?? "term" };
    this.glossary.push(g);
    this.audit("glossary.added", `glossary:${g.id}`, { canonical: g.canonical });
    return this.ok(g);
  }
  async adminDeleteGlossary(id: number) { this.glossary = this.glossary.filter((g) => g.id !== id); this.audit("glossary.removed", `glossary:${id}`); await this.ok(undefined); }
  adminRetention() {
    return this.ok({ audioDaysDefault: 30, confidentialPurgeOnPublish: true, voiceprintIdleDays: 365, sessionIdleMinutes: 60, sessionMaxHours: 10, dsrSlaHours: 72,
      recordingsWithAudio: 1, lastPurgeAt: day(-1, 3).toISOString() });
  }

  // --- Konsol DPO --------------------------------------------------------------------------------
  private dsrs: DsrItem[] = [
    { id: "dsr-a1", kind: "erasure", status: "open", personId: "u-budi", personName: "Budi Santoso", personEmail: "budi@mindminutes.example", meetingId: "m-ops-kemarin",
      meetingTitle: "Rapat Operasional Hub Surabaya (kemarin)", details: "Mohon hapus ucapan saya di menit 13 dari rekaman.", createdAt: hoursFromNow(-77), dueAt: hoursFromNow(-5),
      resolvedAt: null, resolution: "", sla: "overdue" },
    { id: "dsr-a2", kind: "correction", status: "open", personId: "u-sari", personName: "Sari Dewi", personEmail: "sari@mindminutes.example", meetingId: null,
      meetingTitle: null, details: "Nama saya tertulis salah di notulen rapat SLA minggu lalu.", createdAt: hoursFromNow(-54), dueAt: hoursFromNow(18), resolvedAt: null, resolution: "", sla: "soon" },
    { id: "dsr-a3", kind: "restriction", status: "in_progress", personId: "u-andi", personName: "Andi Pratama", personEmail: "andi@mindminutes.example", meetingId: null,
      meetingTitle: null, details: "Mohon jangan pakai suara saya untuk identifikasi otomatis.", createdAt: hoursFromNow(-12), dueAt: hoursFromNow(60), resolvedAt: null, resolution: "", sla: "ok" },
    { id: "dsr-a4", kind: "objection", status: "done", personId: "u-yudi", personName: "Yudi Hartono", personEmail: "yudi@mindminutes.example", meetingId: null,
      meetingTitle: null, details: "Keberatan atas rekaman rapat tanpa pemberitahuan.", createdAt: day(-5).toISOString(), dueAt: day(-2).toISOString(), resolvedAt: day(-3).toISOString(),
      resolution: "Rapat tersebut memakai Catatan Manual; tidak ada rekaman. Bukti persetujuan terlampir.", sla: "done" },
  ];
  private auditLog: AuditRow[] = (() => {
    const acts: Array<[string, string, string, Record<string, unknown>]> = [
      ["person:u-rina", "auth.login", "session:ws-1", { method: "password" }], ["person:u-rina", "audio.played", "recording:rec-1", { start: 13, end: 17 }],
      ["person:u-rina", "candidate.updated", "candidate:c1", { status: "confirmed" }], ["system:retention", "retention.audio_purged", "recording:rec-0", { retention_days: 30 }],
      ["person:u-budi", "privacy.exported", "person:u-budi", {}], ["anonymous", "auth.login_failed", "email:3fa9c1d2e4b5a6f7", { reason: "bad_credentials" }],
      ["person:u-sari", "dsr.created", "dsr:dsr-a2", { kind: "correction" }], ["person:u-rina", "minutes.published", "minutes:mom-sla-1", { version: 1 }],
    ];
    const names: Record<string, string> = { "person:u-rina": "Rina Wulandari", "person:u-budi": "Budi Santoso", "person:u-sari": "Sari Dewi",
      "system:retention": "Sistem (retensi)", anonymous: "Tidak dikenal" };
    return Array.from({ length: 64 }, (_, i) => {
      const [a, action, resource, detail] = acts[i % acts.length]!;
      return { id: 64 - i, at: new Date(Date.now() - (i + 1) * 47 * 60_000).toISOString(), actor: a, actorLabel: names[a] ?? a, action, resource, detail };
    });
  })();
  private audit(action: string, resource: string, detail: Record<string, unknown> = {}) {
    const id = (this.auditLog[0]?.id ?? 0) + 1;
    this.auditLog.unshift({ id, at: new Date().toISOString(), actor: `person:${this.user?.personId ?? "u-rina"}`, actorLabel: this.user?.displayName ?? this.me_, action, resource, detail });
  }

  dpoSummary() {
    const active = this.dsrs.filter((d) => d.status === "open" || d.status === "in_progress").map((d) => ({ ...d, sla: slaOf(d) }));
    return this.ok({ overdue: active.filter((d) => d.sla === "overdue").length, dueSoon: active.filter((d) => d.sla === "soon").length,
      open: active.filter((d) => d.status === "open").length, inProgress: active.filter((d) => d.status === "in_progress").length,
      closed30d: this.dsrs.length - active.length, auditEvents24h: this.auditLog.filter((e) => Date.now() - new Date(e.at).getTime() < 86_400_000).length });
  }
  dpoRequests(status: "active" | "closed" | "all") {
    const all = this.dsrs.map((d) => ({ ...d, sla: slaOf(d) }));
    const act = (d: DsrItem) => d.status === "open" || d.status === "in_progress";
    const list = status === "active" ? all.filter(act).sort((a, b) => a.dueAt.localeCompare(b.dueAt))
      : status === "closed" ? all.filter((d) => !act(d)) : all;
    return this.ok(list);
  }
  async dpoUpdateRequest(id: string, b: { status: "in_progress" | "done" | "rejected"; resolution?: string }) {
    const d = this.dsrs.find((x) => x.id === id);
    if (!d) this.fail("permintaan tidak ada", 404);
    if (d.status === "done" || d.status === "rejected") this.fail("permintaan sudah ditutup", 409);
    if (b.status !== "in_progress" && (b.resolution ?? "").trim().length < 10) this.fail("resolution_required", 422);
    d.status = b.status;
    if (b.resolution?.trim()) d.resolution = b.resolution.trim();
    if (b.status !== "in_progress") d.resolvedAt = new Date().toISOString();
    this.audit("dsr.updated", `dsr:${id}`, { status: b.status });
    return this.ok({ ...d, sla: slaOf(d) });
  }
  dpoAudit(f: { action?: string; q?: string; before?: number | null; limit?: number }) {
    const lim = f.limit ?? 50;
    let rows = this.auditLog.filter((e) => (!f.before || e.id < f.before)
      && (!f.action || (f.action.endsWith(".") ? e.action.startsWith(f.action) : e.action === f.action))
      && (!f.q || e.resource.includes(f.q) || e.actor.includes(f.q)));
    const more = rows.length > lim;
    rows = rows.slice(0, lim);
    return this.ok({ items: rows, nextBefore: more ? rows[rows.length - 1]!.id : null });
  }
  dpoAuditActions() { return this.ok([...new Set(this.auditLog.map((e) => e.action))].sort()); }
  dpoAuditVerify() { this.audit("audit.verified", "audit:chain", { ok: true }); return this.ok({ ok: true, brokenAt: null, count: this.auditLog.length - 1 }); }
}
