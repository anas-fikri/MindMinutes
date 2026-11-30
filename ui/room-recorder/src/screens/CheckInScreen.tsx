import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ArrowLeft, Mic, NotebookPen, QrCode, UserPlus, Volume2 } from "lucide-react";
import type { EngineClient, GuestConsentLink, Meeting, Participant } from "../engine/types";
import { MockEngine } from "../engine/mock";
import { canRecord, consentSummary } from "../recorder/machine";
import { ConsentCheckIn } from "../components/ConsentCheckIn";
import { AddGuestDialog, GuestQrDialog, VerbalConsentDialog } from "../components/Dialogs";
import { StatusBadges } from "../components/basics";

export function CheckInScreen({ engine, meeting, participants, rejected, busy, onParticipants, onStartRecording, onStartManual, onBack }: {
  engine: EngineClient; meeting: Meeting; participants: Participant[]; rejected: boolean; busy: boolean;
  onParticipants: (p: Participant[]) => void; onStartRecording: () => void; onStartManual: () => void; onBack: () => void;
}) {
  const { t } = useTranslation();
  const [addOpen, setAddOpen] = useState(false);
  const [qrFor, setQrFor] = useState<Participant | null>(null);
  const [qrLink, setQrLink] = useState<GuestConsentLink | null>(null);
  const [verbalOpen, setVerbalOpen] = useState(false);
  const s = consentSummary(participants);
  const ready = canRecord(participants);
  const waiting = participants.filter((p) => p.present && p.recordingConsent !== "granted");
  const waitingGuests = waiting.filter((p) => p.kind === "guest");

  // Persetujuan dari ponsel peserta (QR/aplikasi) masuk lewat engine: segarkan berkala selama ada yang menunggu.
  useEffect(() => {
    if (!waiting.length) return;
    const id = setInterval(() => { void engine.refreshParticipants(meeting.id).then(onParticipants); }, 3000);
    return () => clearInterval(id);
  }, [engine, meeting.id, waiting.length, onParticipants]);

  const openQr = async (p: Participant) => {
    setQrFor(p); setQrLink(null);
    setQrLink(await engine.createGuestConsentLink(meeting.id, p.id));
  };

  return (
    <div className="split">
      <div className="panel mm-stack" style={{ gap: "var(--space-4)" }}>
        <div className="mm-row" style={{ justifyContent: "space-between" }}>
          <div className="mm-stack" style={{ gap: 2 }}>
            <span className="mm-cap">{meeting.roomName}</span>
            <strong style={{ font: "600 20px/28px var(--font-sans)" }}>{meeting.title}</strong>
          </div>
          <StatusBadges aiUsage={meeting.aiUsage} retentionDays={meeting.retentionDaysAudio} confidential={meeting.sensitivity === "confidential"} />
        </div>
        <ConsentCheckIn participants={participants}
          onToggleAttendance={(p) => { void engine.setAttendance(meeting.id, p.id, !p.present).then(onParticipants); }} />
        {rejected && <p role="alert" className="mm-banner mm-banner--err">{t("checkin.rejected")}</p>}
        {s.present === 0 && <p className="mm-banner mm-banner--warn">{t("checkin.noPresent")}</p>}
        <p className="mm-cap" style={{ margin: 0 }}>{ready ? t("checkin.hintAll") : t("checkin.hintManual")}</p>
        <div className="mm-row">
          <button type="button" className="mm-btn mm-btn--recording" disabled={!ready || busy} onClick={onStartRecording}>
            <Mic size={18} aria-hidden />{t("checkin.startRecording")}
          </button>
          <button type="button" className={`mm-btn ${ready ? "mm-btn--secondary" : "mm-btn--primary"}`} disabled={busy || s.present === 0} onClick={onStartManual}>
            <NotebookPen size={18} aria-hidden />{t("checkin.startManual")}
          </button>
          <button type="button" className="mm-btn mm-btn--ghost" onClick={onBack}><ArrowLeft size={18} aria-hidden />{t("checkin.back")}</button>
        </div>
      </div>

      <aside className="panel mm-stack" aria-label={t("guest.qrTitle")}>
        <button type="button" className="mm-btn mm-btn--secondary" onClick={() => setAddOpen(true)}><UserPlus size={18} aria-hidden />{t("checkin.addGuest")}</button>
        {waitingGuests.map((g) => (
          <button key={g.id} type="button" className="mm-btn mm-btn--secondary" onClick={() => void openQr(g)}>
            <QrCode size={18} aria-hidden />{t("checkin.guestQr")} · {g.displayName}
          </button>
        ))}
        <button type="button" className="mm-btn mm-btn--secondary" disabled={!waiting.length} onClick={() => setVerbalOpen(true)}>
          <Volume2 size={18} aria-hidden />{t("checkin.verbal")}
        </button>
      </aside>

      <AddGuestDialog open={addOpen} onOpenChange={setAddOpen} onAdd={(name) => { void engine.addGuest(meeting.id, name).then(onParticipants); }} />
      <GuestQrDialog open={!!qrFor} onOpenChange={(o) => { if (!o) setQrFor(null); }} link={qrLink} guestName={qrFor?.displayName ?? ""}
        onMockScan={engine instanceof MockEngine && qrFor ? () => {
          engine.simulateGuestScan(meeting.id, qrFor.id);
          void engine.refreshParticipants(meeting.id).then(onParticipants);
          setQrFor(null);
        } : undefined} />
      <VerbalConsentDialog open={verbalOpen} onOpenChange={setVerbalOpen} candidates={waiting}
        retentionDays={meeting.retentionDaysAudio} noticeVersion={meeting.noticeVersion}
        onSubmit={async (ids, clip) => { onParticipants(await engine.submitVerbalConsent(meeting.id, ids, clip, meeting.noticeVersion)); }} />
    </div>
  );
}
