import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ArrowLeft, Gavel, ListChecks, Plus, Send } from "lucide-react";
import { ApiError, type Candidate, type CandidatePatch, type MeetingDetail, type PublishCheck, type ReviewClient, type Segment } from "../api";
import { computeQueue, formatDate, type QueueItem } from "../review/queue";
import { CandidateCard } from "../components/CandidateCard";
import { Modal, RenameDialog, StatusBadges } from "../components/common";
import { PublishGate, ReviewQueue } from "../components/Queue";
import { Transcript } from "../components/Transcript";

export function ReviewScreen({ client, meetingId, onBack, onPublished, notify }: {
  client: ReviewClient; meetingId: string; onBack: () => void; onPublished: () => void; notify: (m: string) => void;
}) {
  const { t } = useTranslation();
  const [meeting, setMeeting] = useState<MeetingDetail | null>(null);
  const [segs, setSegs] = useState<Segment[]>([]);
  const [cands, setCands] = useState<Candidate[]>([]);
  const [check, setCheck] = useState<PublishCheck | null>(null);
  const [total, setTotal] = useState<number | null>(null);
  const [focus, setFocus] = useState(0);
  const [activeSeg, setActiveSeg] = useState<string | null>(null);
  const [renameCluster, setRenameCluster] = useState<string | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notes, setNotes] = useState("");
  const [adding, setAdding] = useState<"decision" | "action" | null>(null);
  const [newText, setNewText] = useState("");
  const [audioSrc, setAudioSrc] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement>(null);

  const fail = useCallback((e: unknown) => notify(t("err.generic", { msg: e instanceof Error ? e.message : String(e) })), [notify, t]);

  // Hanya respons muat-ulang TERBARU yang diterapkan: respons lama yang tiba belakangan tidak boleh menimpa state baru.
  const reloadSeq = useRef(0);
  const reload = useCallback(async () => {
    const my = ++reloadSeq.current;
    const [m, s, c, k] = await Promise.all([client.getMeeting(meetingId), client.transcript(meetingId), client.candidates(meetingId), client.publishCheck(meetingId)]);
    if (my === reloadSeq.current) { setMeeting(m); setSegs(s); setCands(c); setCheck(k); }
    return { s, c, m };
  }, [client, meetingId]);

  useEffect(() => {
    reload().then(({ s, c, m }) => { setTotal(computeQueue(s, c).length); setNotes(m.reviewNotes); }).catch(fail);
  }, [reload, fail]);

  const queue = useMemo(() => computeQueue(segs, cands), [segs, cands]);
  const readOnly = meeting?.status !== "ready_for_review";
  const current: QueueItem | undefined = queue[Math.min(focus, Math.max(0, queue.length - 1))];
  useEffect(() => { if (total !== null && queue.length > total) setTotal(queue.length); }, [queue.length, total]);

  const play = useCallback(async (start: number, end: number) => {
    if (!meeting) return;
    try {
      const url = await client.audioUrl(meeting.id, Math.max(0, start), Math.min(end, start + 60));
      setAudioSrc((old) => { if (old) URL.revokeObjectURL(old); return url; });
      setTimeout(() => { void audioRef.current?.play().catch(() => undefined); }, 0);
    } catch (e) {
      notify(e instanceof ApiError && e.status === 410 ? t("review.audioGone") : t("err.generic", { msg: String(e) }));
    }
  }, [client, meeting, notify, t]);

  const patch = useCallback(async (id: string, p: CandidatePatch) => {
    try { await client.patchCandidate(id, p); await reload(); } catch (e) { fail(e); }
  }, [client, reload, fail]);

  const reveal = (it: QueueItem) => {
    setActiveSeg(it.segmentId);
    const el = document.getElementById(it.kind === "action_owner" || it.kind === "decision" ? `cand-${it.targetId}` : `seg-${it.segmentId}`);
    el?.scrollIntoView({ block: "center", behavior: "smooth" });
    if (it.kind === "action_owner" || it.kind === "decision") (el as HTMLElement | null)?.focus({ preventScroll: true });
  };

  const primary = useCallback(async (it: QueueItem) => {
    const seg = segs.find((s) => s.id === it.segmentId);
    if (it.kind === "decision") return patch(it.targetId, { status: "confirmed" });
    if (it.kind === "action_owner") {
      const c = cands.find((x) => x.id === it.targetId);
      if (c?.ownerParticipantId) return patch(it.targetId, { status: "confirmed" });
      reveal(it);
      document.querySelector<HTMLSelectElement>(`#cand-${it.targetId} select`)?.focus();
      return;
    }
    if (it.kind === "unknown_speaker" || it.kind === "name_suggestion") return setRenameCluster(it.targetId);
    if (seg) return play(seg.start, seg.end);
  }, [segs, cands, patch, play]);

  useEffect(() => {
    if (readOnly) return;
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      if (e.ctrlKey || e.metaKey || e.altKey || el?.closest("input, textarea, select, [role=dialog]")) return;
      if (!current && !["j", "k"].includes(e.key)) return;
      if (e.key === "j") { e.preventDefault(); const n = Math.min(focus + 1, queue.length - 1); setFocus(n); if (queue[n]) reveal(queue[n]); }
      else if (e.key === "k") { e.preventDefault(); const n = Math.max(focus - 1, 0); setFocus(n); if (queue[n]) reveal(queue[n]); }
      else if (e.key === "Enter" && current && !el?.closest("button")) { e.preventDefault(); void primary(current); }
      else if (e.key === "e" && current) { e.preventDefault(); reveal(current); }
      else if (e.key === " " && current?.segmentId) {
        const s = segs.find((x) => x.id === current.segmentId);
        if (s) { e.preventDefault(); void play(Math.max(0, s.start - 1), s.start + 4); }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [readOnly, current, focus, queue, primary, segs, play]);

  if (!meeting) return <p className="mm-muted" aria-busy="true">{t("review.loading")}</p>;
  const decisions = cands.filter((c) => c.kind === "decision" && c.status !== "dismissed");
  const actions = cands.filter((c) => c.kind === "action" && c.status !== "dismissed");
  const dismissed = cands.filter((c) => c.status === "dismissed");
  const renameSegs = segs.filter((s) => s.clusterId === renameCluster);
  const cardFor = (c: Candidate) => {
    const src = segs.find((s) => s.id === c.segmentIds[0]);
    return <CandidateCard key={c.id} c={c} participants={meeting.participants} readOnly={readOnly}
      focused={current?.targetId === c.id} onPatch={(p) => patch(c.id, p)}
      onPlaySource={src && meeting.audioAvailable ? () => { setActiveSeg(src.id); void play(src.start, src.end); } : undefined} />;
  };

  return (
    <div className="mm-stack" style={{ gap: "var(--space-5)" }}>
      <header className="mm-row" style={{ justifyContent: "space-between", alignItems: "flex-start" }}>
        <div className="mm-stack" style={{ gap: 4 }}>
          <button type="button" className="mm-btn mm-btn--ghost" style={{ alignSelf: "flex-start", paddingLeft: 0 }} onClick={onBack}><ArrowLeft size={16} aria-hidden />{t("review.back")}</button>
          <h1 className="mm-h page-title">{meeting.title}</h1>
          <span className="mm-cap">{formatDate(meeting.startsAt)} · {meeting.roomName} · {meeting.participants.length} peserta</span>
        </div>
        <StatusBadges aiUsage={meeting.aiUsage} mode={meeting.mode} retentionDays={meeting.retentionDaysAudio} confidential={meeting.sensitivity === "confidential"} />
      </header>
      {readOnly && <p className="mm-banner mm-banner--ok" role="status">{t("review.readOnly")}</p>}
      {audioSrc && <audio ref={audioRef} className="player" controls src={audioSrc} aria-label="Pemutar audio sumber" />}

      <div className={`review-grid${readOnly ? " review-grid--readonly" : ""}`}>
        {!readOnly && (
          <aside className="queue-col mm-stack" style={{ gap: "var(--space-5)" }} aria-label={t("queue.title")}>
            <ReviewQueue items={queue} total={total ?? queue.length} focusedKey={current?.key ?? null}
              onSelect={(it) => { setFocus(queue.indexOf(it)); reveal(it); }} />
            <PublishGate check={check} busy={busy} readOnly={readOnly} onPublish={() => setConfirmOpen(true)} />
          </aside>
        )}
        <section className="panel" aria-labelledby="tr-title">
          <h2 id="tr-title" className="mm-h" style={{ marginBottom: "var(--space-3)" }}>{t("review.transcript")}</h2>
          <Transcript segments={segs} activeSegmentId={activeSeg} readOnly={readOnly}
            onPlay={(s) => { setActiveSeg(s.id); void play(s.start, s.end); }}
            onRename={(cl) => setRenameCluster(cl)}
            onSaveText={async (s, text) => { try { await client.patchSegment(s.id, text); await reload(); } catch (e) { fail(e); } }} />
        </section>

        <div className="mm-stack mom-col" style={{ gap: "var(--space-5)" }}>
          <section className="panel mm-stack" aria-labelledby="mom-title">
            <h2 id="mom-title" className="mm-h">{t("review.minutes")}</h2>
            <h3 className="sec-title"><Gavel size={18} aria-hidden />{t("review.decisions")}</h3>
            {decisions.map(cardFor)}
            <h3 className="sec-title"><ListChecks size={18} aria-hidden />{t("review.actions")}</h3>
            {actions.map(cardFor)}
            {!readOnly && (adding ? (
              <form className="mm-stack" onSubmit={async (e) => {
                e.preventDefault();
                try { await client.createCandidate(meeting.id, { kind: adding, quote: newText }); setNewText(""); setAdding(null); await reload(); } catch (er) { fail(er); }
              }}>
                <textarea className="mm-textarea mm-textarea--sm" aria-label={t(adding === "decision" ? "review.addDecision" : "review.addAction")}
                  placeholder={t("review.newPlaceholder")} value={newText} onChange={(e) => setNewText(e.target.value)} autoFocus />
                <div className="mm-row"><button type="submit" className="mm-btn mm-btn--primary" disabled={!newText.trim()}>{t("review.add")}</button>
                  <button type="button" className="mm-btn mm-btn--ghost" onClick={() => setAdding(null)}>{t("review.cancel")}</button></div>
              </form>
            ) : (
              <div className="mm-row">
                <button type="button" className="mm-btn mm-btn--secondary" onClick={() => setAdding("decision")}><Plus size={16} aria-hidden />{t("review.addDecision")}</button>
                <button type="button" className="mm-btn mm-btn--secondary" onClick={() => setAdding("action")}><Plus size={16} aria-hidden />{t("review.addAction")}</button>
              </div>
            ))}
            {dismissed.length > 0 && (
              <details className="mm-details"><summary>{t("review.dismissed", { count: dismissed.length })}</summary>
                <div className="mm-stack" style={{ marginTop: "var(--space-3)" }}>{dismissed.map(cardFor)}</div></details>
            )}
            <h3 className="sec-title">{t("review.notes")}</h3>
            <textarea className="mm-textarea" aria-label={t("review.notes")} placeholder={t("review.notesPlaceholder")} value={notes} disabled={readOnly}
              onChange={(e) => setNotes(e.target.value)}
              onBlur={async () => { if (notes !== meeting.reviewNotes) { try { await client.putNotes(meeting.id, notes); await reload(); notify(t("review.saved")); } catch (e) { fail(e); } } }} />
            <h3 className="sec-title">{t("review.participants")}</h3>
            <p className="mm-cap" style={{ margin: 0 }}>{meeting.participants.map((p) => p.displayName).join(" · ")}</p>
          </section>
        </div>
      </div>

      <RenameDialog key={renameCluster ?? "none"} open={renameCluster !== null} onOpenChange={(o) => { if (!o) setRenameCluster(null); }}
        currentName={renameSegs[0]?.displayName ?? ""} count={renameSegs.length} participants={meeting.participants}
        onSubmit={async (body) => { if (!renameCluster) return; try { await client.setClusterIdentity(meeting.id, renameCluster, body); await reload(); } catch (e) { fail(e); } }} />
      <Modal open={confirmOpen} onOpenChange={setConfirmOpen} title={t("publish.confirmTitle")} description={t("publish.confirmDesc", { n: meeting.participants.length })} icon={<Send size={20} aria-hidden />}>
        <div className="mm-choices">
          <button type="button" className="mm-btn mm-btn--secondary" onClick={() => setConfirmOpen(false)}>{t("publish.cancel")}</button>
          <button type="button" className="mm-btn mm-btn--primary" disabled={busy} onClick={async () => {
            setBusy(true);
            try {
              const r = await client.publish(meeting.id);
              setConfirmOpen(false);
              if (r.ok) { notify(t("publish.done", { v: r.minutes.version })); onPublished(); } else { setCheck({ ok: false, checks: r.checks }); }
            } catch (e) { fail(e); } finally { setBusy(false); }
          }}>{t("publish.confirm")}</button>
        </div>
      </Modal>
    </div>
  );
}
