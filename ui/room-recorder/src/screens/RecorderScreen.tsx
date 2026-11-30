import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Check, Clock, Pause, Play, QrCode, Square, UserPlus, Volume2, WifiOff } from "lucide-react";
import type { Bookmark, BookmarkKind, EngineClient, GuestConsentLink, Meeting, Participant } from "../engine/types";
import { MockEngine } from "../engine/mock";
import { canRecord, consentSummary, type Phase, type PauseReason } from "../recorder/machine";
import type { QualityIssue } from "../recorder/quality";
import type { UploadStatus } from "../recorder/uploadQueue";
import { formatDuration } from "../recorder/hooks";
import { MarkButtons, QualityCoach, RecordingIndicator, StatusBadges, type IndicatorState } from "../components/basics";
import { AddGuestDialog, ConfirmDialog, GuestQrDialog, VerbalConsentDialog } from "../components/Dialogs";

export function RecorderScreen(props: {
  engine: EngineClient; meeting: Meeting; participants: Participant[]; phase: Phase; pauseReason: PauseReason | null;
  elapsedMs: number; bookmarks: Bookmark[]; quality: QualityIssue; upload: UploadStatus; online: boolean;
  onParticipants: (p: Participant[]) => void; onMark: (k: BookmarkKind) => void;
  onPause: () => void; onResume: () => void; onFinish: () => void;
}) {
  const { engine, meeting, participants, phase, pauseReason, elapsedMs, bookmarks, quality, upload, online } = props;
  const { t } = useTranslation();
  const [addOpen, setAddOpen] = useState(false);
  const [finishOpen, setFinishOpen] = useState(false);
  const [verbalOpen, setVerbalOpen] = useState(false);
  const [qrFor, setQrFor] = useState<Participant | null>(null);
  const [qrLink, setQrLink] = useState<GuestConsentLink | null>(null);
  const s = consentSummary(participants);
  const waiting = participants.filter((p) => p.present && p.recordingConsent !== "granted");
  const late = phase === "paused" && pauseReason === "late_joiner";
  const ready = canRecord(participants);
  const last = bookmarks[bookmarks.length - 1];
  const indicator: IndicatorState = phase === "recording" ? "recording" : phase === "finishing" ? "finishing" : late ? "pausedLate" : "paused";

  useEffect(() => {
    if (!late || !waiting.length) return;
    const id = setInterval(() => { void engine.refreshParticipants(meeting.id).then(props.onParticipants); }, 3000);
    return () => clearInterval(id);
  }, [engine, meeting.id, late, waiting.length, props.onParticipants]);

  return (
    <div className="mm-recorder">
      <div className="mm-recorder__top">
        <div className="mm-stack" style={{ gap: "var(--space-1)" }}>
          <span className="mm-cap">{meeting.roomName}</span>
          <strong style={{ font: "600 20px/28px var(--font-sans)" }}>{meeting.title}</strong>
        </div>
        <StatusBadges aiUsage={meeting.aiUsage} retentionDays={meeting.retentionDaysAudio} confidential={meeting.sensitivity === "confidential"} />
      </div>

      <div className="mm-row" style={{ justifyContent: "space-between" }}>
        <RecordingIndicator state={indicator} size="lg" />
        <span className="mm-recorder__timer" aria-label={t("rec.duration")} data-testid="timer">{formatDuration(elapsedMs)}</span>
      </div>

      {late && (
        <div className={`mm-banner ${ready ? "mm-banner--ok" : "mm-banner--warn"}`} role="status">
          {ready ? <Check size={18} aria-hidden /> : <Pause size={18} aria-hidden />}
          <span style={{ flex: 1 }}>{ready ? t("rec.lateReady") : t("rec.lateBanner")}</span>
          {!ready && waiting.filter((p) => p.kind === "guest").map((g) => (
            <button key={g.id} type="button" className="mm-btn mm-btn--secondary"
              onClick={async () => { setQrFor(g); setQrLink(null); setQrLink(await engine.createGuestConsentLink(meeting.id, g.id)); }}>
              <QrCode size={16} aria-hidden />{g.displayName}
            </button>
          ))}
          {!ready && <button type="button" className="mm-btn mm-btn--secondary" onClick={() => setVerbalOpen(true)}><Volume2 size={16} aria-hidden />{t("checkin.verbal")}</button>}
        </div>
      )}

      <MarkButtons onMark={props.onMark} disabled={phase === "finishing"} />
      <QualityCoach issue={phase === "recording" ? quality : "ok"} />

      <div className="mm-recorder__bottom">
        <div className="mm-row">
          <span className={`mm-status ${s.notYet ? "mm-status--pending" : "mm-status--granted"}`}>
            {s.notYet ? <Clock size={16} aria-hidden /> : <Check size={16} aria-hidden />}{t("rec.consentOk", { granted: s.granted, present: s.present })}
          </span>
          <span className="mm-cap">
            {t("rec.marks", { count: bookmarks.length })}
            {last && ` · ${t("rec.lastMark", { kind: t(`mark.kind_${last.kind}`), at: formatDuration(last.at * 1000) })}`}
          </span>
          {!online && <span className="mm-badge mm-badge--warning"><WifiOff size={16} aria-hidden />{t("upload.offline")}</span>}
          {upload.pending > 1 && <span className="mm-cap">{t("upload.pending", { count: upload.pending })}</span>}
        </div>
        <div className="mm-row">
          <button type="button" className="mm-btn mm-btn--ghost" onClick={() => setAddOpen(true)} disabled={phase === "finishing"}>
            <UserPlus size={18} aria-hidden />{t("rec.addParticipant")}
          </button>
          {phase === "recording"
            ? <button type="button" className="mm-btn mm-btn--secondary" onClick={props.onPause}><Pause size={18} aria-hidden />{t("rec.pause")}</button>
            : <button type="button" className="mm-btn mm-btn--secondary" onClick={props.onResume} disabled={!ready || phase === "finishing"}><Play size={18} aria-hidden />{t("rec.resume")}</button>}
          <button type="button" className="mm-btn mm-btn--primary" onClick={() => setFinishOpen(true)} disabled={phase === "finishing"}>
            <Square size={18} aria-hidden />{t("rec.finish")}
          </button>
        </div>
      </div>

      <AddGuestDialog open={addOpen} onOpenChange={setAddOpen}
        absentInvitees={participants.filter((p) => !p.present)}
        onMarkPresent={(p) => { void engine.setAttendance(meeting.id, p.id, true).then(props.onParticipants); }}
        onAdd={(name) => { void engine.addGuest(meeting.id, name).then(props.onParticipants); }} />
      <GuestQrDialog open={!!qrFor} onOpenChange={(o) => { if (!o) setQrFor(null); }} link={qrLink} guestName={qrFor?.displayName ?? ""}
        onMockScan={engine instanceof MockEngine && qrFor ? () => {
          engine.simulateGuestScan(meeting.id, qrFor.id);
          void engine.refreshParticipants(meeting.id).then(props.onParticipants);
          setQrFor(null);
        } : undefined} />
      <VerbalConsentDialog open={verbalOpen} onOpenChange={setVerbalOpen} candidates={waiting}
        retentionDays={meeting.retentionDaysAudio} noticeVersion={meeting.noticeVersion}
        onSubmit={async (ids, clip) => { props.onParticipants(await engine.submitVerbalConsent(meeting.id, ids, clip, meeting.noticeVersion)); }} />
      <ConfirmDialog open={finishOpen} onOpenChange={setFinishOpen} title={t("rec.finishTitle")} description={t("rec.finishDesc")}
        confirmLabel={t("rec.finishConfirm")} cancelLabel={t("rec.finishCancel")} onConfirm={props.onFinish} />
    </div>
  );
}
