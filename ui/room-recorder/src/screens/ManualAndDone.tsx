import { useState } from "react";
import { useTranslation } from "react-i18next";
import { CheckCircle2, Save, UploadCloud } from "lucide-react";
import type { Bookmark, BookmarkKind, Meeting } from "../engine/types";
import type { UploadStatus } from "../recorder/uploadQueue";
import { formatDuration } from "../recorder/hooks";
import { MarkButtons, RecordingIndicator, StatusBadges } from "../components/basics";

/** Mode Catatan Manual: dipakai bila tidak semua peserta setuju direkam (D-003). Tanpa audio. */
export function ManualNotesScreen({ meeting, elapsedMs, bookmarks, onMark, onSave }: {
  meeting: Meeting; elapsedMs: number; bookmarks: Bookmark[];
  onMark: (k: BookmarkKind, note?: string) => void; onSave: (notes: string) => void;
}) {
  const { t } = useTranslation();
  const [notes, setNotes] = useState("");
  const [markNote, setMarkNote] = useState("");
  return (
    <div className="mm-recorder">
      <div className="mm-recorder__top">
        <div className="mm-stack" style={{ gap: "var(--space-1)" }}>
          <span className="mm-cap">{meeting.roomName}</span>
          <strong style={{ font: "600 20px/28px var(--font-sans)" }}>{meeting.title}</strong>
        </div>
        <StatusBadges aiUsage="manual" />
      </div>
      <div className="mm-row" style={{ justifyContent: "space-between" }}>
        <RecordingIndicator state="manual" size="lg" />
        <span className="mm-recorder__timer" aria-label={t("rec.duration")}>{formatDuration(elapsedMs)}</span>
      </div>
      <p className="mm-muted" style={{ margin: 0 }}>{t("manual.desc")}</p>
      <label className="mm-stack" style={{ gap: 4 }}>
        <span className="mm-cap">{t("manual.markNote")}</span>
        <input className="mm-input" value={markNote} onChange={(e) => setMarkNote(e.target.value)} maxLength={200} />
      </label>
      <MarkButtons onMark={(k) => { onMark(k, markNote.trim() || undefined); setMarkNote(""); }} />
      {bookmarks.length > 0 && (
        <ul className="mm-stack" style={{ margin: 0, paddingLeft: "var(--space-5)" }}>
          {bookmarks.map((b) => <li key={b.id}><span className="mm-num">{formatDuration(b.at * 1000)}</span> · {t(`mark.kind_${b.kind}`)}{b.note ? `: ${b.note}` : ""}</li>)}
        </ul>
      )}
      <label className="mm-stack" style={{ gap: 4 }}>
        <span className="mm-cap">{t("manual.notes")}</span>
        <textarea className="mm-textarea" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder={t("manual.placeholder")} />
      </label>
      <div className="mm-row" style={{ justifyContent: "flex-end" }}>
        <button type="button" className="mm-btn mm-btn--primary" onClick={() => onSave(notes)}><Save size={18} aria-hidden />{t("manual.save")}</button>
      </div>
    </div>
  );
}

export function DoneScreen({ mode, elapsedMs, chunks, marks, upload, onNext }: {
  mode: "recorded" | "manual_notes" | null; elapsedMs: number; chunks: number; marks: number; upload: UploadStatus; onNext: () => void;
}) {
  const { t } = useTranslation();
  const uploading = mode === "recorded" && (upload.pending > 0 || upload.uploading || upload.failures > 0);
  return (
    <section className="panel mm-stack" style={{ maxWidth: 640, margin: "0 auto", gap: "var(--space-4)" }} aria-labelledby="done-title">
      <h1 id="done-title" className="mm-h" style={{ fontSize: 24, lineHeight: "32px" }}>{t("done.title")}</h1>
      <p style={{ margin: 0 }}>
        {mode === "recorded" ? t("done.recorded", { duration: formatDuration(elapsedMs), chunks, marks }) : t("done.manual", { marks })}
      </p>
      {mode === "recorded" && (
        <p className={`mm-banner ${uploading ? "mm-banner--warn" : "mm-banner--ok"}`} role="status" data-testid="upload-status">
          {uploading ? <UploadCloud size={18} aria-hidden /> : <CheckCircle2 size={18} aria-hidden />}
          {uploading ? (upload.failures ? t("upload.retry") : t("done.uploading")) : t("done.uploaded")}
        </p>
      )}
      <p className="mm-cap" style={{ margin: 0 }}>{t("done.review")}</p>
      <button type="button" className="mm-btn mm-btn--primary" onClick={onNext}>{t("done.next")}</button>
    </section>
  );
}
