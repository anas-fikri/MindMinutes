import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Gavel, ListChecks, NotebookPen, Server, ShieldAlert, Star, Timer, TriangleAlert } from "lucide-react";
import type { AiUsage, BookmarkKind } from "../engine/types";
import type { QualityIssue } from "../recorder/quality";
import { formatDuration } from "../recorder/hooks";

const ICON = { size: 16, "aria-hidden": true } as const;

export type IndicatorState = "armed" | "recording" | "paused" | "pausedLate" | "finishing" | "manual";

/** RecordingIndicator (design system): status rekam yang selalu terlihat. */
export function RecordingIndicator({ state, elapsedMs, size = "md" }: { state: IndicatorState; elapsedMs?: number; size?: "md" | "lg" }) {
  const { t } = useTranslation();
  const dataState = state === "pausedLate" ? "paused" : state === "finishing" ? "processing" : state;
  const label = t(`rec.${state === "pausedLate" ? "pausedLate" : state}`);
  return (
    <span className={`mm-rec${size === "lg" ? " mm-rec--lg" : ""}`} data-state={dataState} role="status" aria-live="polite">
      {state === "manual" ? <NotebookPen {...ICON} /> : state === "finishing" ? <Timer {...ICON} /> : <span className="mm-rec__dot" />}
      {label}
      {state === "recording" && elapsedMs !== undefined && size === "md" && <span className="mm-num"> {formatDuration(elapsedMs)}</span>}
    </span>
  );
}

/** AIUsageBadge + RetentionBadge + ProcessingRegionBadge. */
export function StatusBadges({ aiUsage, retentionDays, confidential }: { aiUsage: AiUsage; retentionDays?: number; confidential?: boolean }) {
  const { t } = useTranslation();
  return (
    <div className="mm-row">
      <span className={`mm-badge${aiUsage === "local-ai" ? " mm-badge--ai" : ""}`}>
        {aiUsage === "manual" ? <NotebookPen {...ICON} /> : <Server {...ICON} />}
        {t(aiUsage === "local-ai" ? "badge.aiLocal" : aiUsage === "manual" ? "badge.aiManual" : "badge.aiDefault")}
      </span>
      {retentionDays !== undefined && <span className="mm-badge"><Timer {...ICON} />{t("badge.retention", { days: retentionDays })}</span>}
      {confidential && <span className="mm-badge mm-badge--privacy"><ShieldAlert {...ICON} />{t("badge.confidential")}</span>}
    </div>
  );
}

/** AudioQualityCoach: hanya muncul saat ada masalah. */
export function QualityCoach({ issue }: { issue: QualityIssue }) {
  const { t } = useTranslation();
  if (issue === "ok" || issue === "silent") return null;
  return <div className="mm-coach" role="status"><TriangleAlert {...ICON} />{t(`quality.${issue}`)}</div>;
}

const MARKS: Array<{ kind: BookmarkKind; key: string; Icon: typeof Gavel }> = [
  { kind: "decision", key: "k", Icon: Gavel },
  { kind: "action", key: "t", Icon: ListChecks },
  { kind: "important", key: "p", Icon: Star },
];

/** MarkButtons: Tandai Keputusan / Tugas / Penting + pintasan keyboard K/T/P. */
export function MarkButtons({ onMark, disabled }: { onMark: (kind: BookmarkKind) => void; disabled?: boolean }) {
  const { t } = useTranslation();
  useEffect(() => {
    if (disabled) return;
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      if (e.ctrlKey || e.metaKey || e.altKey || el?.closest("input, textarea, [contenteditable=true], [role=dialog]")) return;
      const m = MARKS.find((x) => x.key === e.key.toLowerCase());
      if (m) { e.preventDefault(); onMark(m.kind); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onMark, disabled]);
  return (
    <div className="mm-marks" role="group" aria-label={t("mark.group")}>
      {MARKS.map(({ kind, key, Icon }) => (
        <button key={kind} type="button" className="mm-mark" disabled={disabled} aria-keyshortcuts={key.toUpperCase()} onClick={() => onMark(kind)}>
          <Icon size={28} aria-hidden />
          {t(`mark.${kind}`)}
        </button>
      ))}
    </div>
  );
}

/** Toast dengan aksi (mis. Urungkan). */
export function Toast({ message, actionLabel, onAction }: { message: string; actionLabel?: string; onAction?: () => void }) {
  return (
    <div className="mm-toast" role="status" aria-live="polite">
      <span>{message}</span>
      {actionLabel && onAction && <button type="button" onClick={onAction}>{actionLabel}</button>}
    </div>
  );
}
