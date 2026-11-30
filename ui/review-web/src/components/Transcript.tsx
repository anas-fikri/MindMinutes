import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { MessagesSquare, Pencil, TriangleAlert } from "lucide-react";
import type { Segment } from "../api/types";
import { formatTime } from "../review/queue";
import { SpeakerChip, speakerColor } from "./common";

/** Garis bawah halus pada kata hasil koreksi glosarium; arahkan kursor untuk teks asli (kebijakan AI §3.1). */
function withCorrections(text: string, seg: Segment, fixedTitle: (from: string) => string): ReactNode {
  const fixes = seg.corrections.filter((c) => c.rule !== "manual" && text.includes(c.to));
  if (!fixes.length) return text;
  const parts: ReactNode[] = [];
  let rest = text, k = 0;
  for (const f of fixes) {
    const i = rest.indexOf(f.to);
    if (i < 0) continue;
    parts.push(rest.slice(0, i), <span key={k++} className="mm-word--fixed" title={fixedTitle(f.from)}>{f.to}</span>);
    rest = rest.slice(i + f.to.length);
  }
  parts.push(rest);
  return parts;
}

export function Transcript({ segments, activeSegmentId, readOnly, onPlay, onRename, onSaveText }: {
  segments: Segment[]; activeSegmentId: string | null; readOnly: boolean;
  onPlay: (s: Segment) => void; onRename: (clusterId: string) => void; onSaveText: (s: Segment, text: string) => void;
}) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  return (
    <div className="transcript">
      {segments.map((s) => {
        const unknown = s.identitySource === "unknown";
        const initials = s.displayName.split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase();
        return (
          <article key={s.id} id={`seg-${s.id}`} className="mm-seg" data-review={s.needsReview && !unknown} data-unknown={unknown}
            data-active={s.id === activeSegmentId} aria-label={`${s.displayName}, ${formatTime(s.start)}`}>
            {unknown
              ? <span className="mm-avatar mm-avatar--unknown" aria-hidden>?</span>
              : <span className="mm-avatar" aria-hidden style={{ ["--spk" as string]: speakerColor(s.clusterId) }}>{initials}</span>}
            <div style={{ minWidth: 0 }}>
              <div className="mm-seg__head">
                <SpeakerChip name={s.displayName} source={s.identitySource} clusterId={s.clusterId} confidence={s.confidence}
                  disabled={readOnly} onClick={() => onRename(s.clusterId)} />
                <button type="button" className="mm-seg__time" onClick={() => onPlay(s)} aria-label={t("seg.play", { t: formatTime(s.start) })}>
                  {formatTime(s.start)}
                </button>
                {s.overlap && <span className="mm-tag"><MessagesSquare size={14} aria-hidden />{t("seg.overlap")}</span>}
                {s.flags.includes("isolated_short_phrase") && <span className="mm-tag"><TriangleAlert size={14} aria-hidden />{t("seg.isolated")}</span>}
                {s.flags.includes("not_me_reported") && <span className="mm-tag">{t("seg.notMe")}</span>}
                {s.corrections.some((c) => c.rule === "manual") && <span className="mm-tag">{t("seg.manualFix")}</span>}
                {!readOnly && editing !== s.id && (
                  <button type="button" className="icon-btn" aria-label={`${t("seg.edit")} ${formatTime(s.start)}`} onClick={() => { setEditing(s.id); setDraft(s.text); }}>
                    <Pencil size={14} aria-hidden />
                  </button>
                )}
              </div>
              {editing === s.id ? (
                <form className="mm-row" onSubmit={(e) => { e.preventDefault(); onSaveText(s, draft); setEditing(null); }}>
                  <textarea className="mm-textarea mm-textarea--sm" aria-label={t("seg.edit")} value={draft} onChange={(e) => setDraft(e.target.value)} autoFocus
                    onKeyDown={(e) => { if (e.key === "Escape") setEditing(null); }} />
                  <button type="submit" className="mm-btn mm-btn--primary">{t("seg.save")}</button>
                </form>
              ) : (
                <p className="mm-seg__text">{withCorrections(s.text, s, (from) => t("seg.fixed", { from }))}</p>
              )}
            </div>
          </article>
        );
      })}
    </div>
  );
}
