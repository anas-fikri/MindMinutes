import { useState } from "react";
import { useTranslation } from "react-i18next";
import { CheckCircle2, TriangleAlert } from "lucide-react";
import type { PublishCheck } from "../api/types";
import type { QueueItem } from "../review/queue";

const COLLAPSED = 5;

/** ReviewQueue (design system §4.6): diurutkan berdasar dampak, keyboard-first. */
export function ReviewQueue({ items, total, focusedKey, onSelect }: { items: QueueItem[]; total: number; focusedKey: string | null; onSelect: (i: QueueItem) => void }) {
  const { t } = useTranslation();
  const [expanded, setExpanded] = useState(false);
  const done = Math.max(0, total - items.length);
  // Ringkas secara default; item yang sedang difokus (J/K) selalu ikut terlihat.
  const focusedAt = items.findIndex((i) => i.key === focusedKey);
  const shown = expanded ? items.length : Math.max(COLLAPSED, focusedAt + 1);
  return (
    <section className="mm-stack" aria-labelledby="q-title">
      <div className="mm-row" style={{ justifyContent: "space-between" }}>
        <h2 id="q-title" className="col-title" style={{ margin: 0 }}>{t("queue.title")}</h2>
        <span className="mm-cap mm-num" data-testid="queue-progress">{t("queue.progress", { done, total })}</span>
      </div>
      <div className="mm-progress" role="progressbar" aria-valuemin={0} aria-valuemax={total} aria-valuenow={done} aria-label={t("queue.title")}>
        <i style={{ width: `${total ? (done / total) * 100 : 100}%` }} />
      </div>
      {items.length === 0 ? (
        <p className="mm-banner mm-banner--ok" role="status">{t("queue.empty")}</p>
      ) : (
        <ul className="mm-queue" aria-label={t("queue.title")}>
          {items.slice(0, shown).map((it, i) => (
            <li key={it.key} aria-current={it.key === focusedKey}>
              <span className="mm-queue__n">{i + 1}</span>
              <button type="button" className="queue-btn" onClick={() => onSelect(it)}>
                <b>{it.title}</b><span className="mm-cap queue-detail">{it.detail}</span>
              </button>
              {it.key === focusedKey && <span className="mm-kbd" aria-hidden>Enter</span>}
            </li>
          ))}
        </ul>
      )}
      {items.length > COLLAPSED && (
        <button type="button" className="linkish" style={{ alignSelf: "flex-start" }} aria-expanded={expanded} onClick={() => setExpanded((v) => !v)}>
          {expanded ? t("queue.less") : t("queue.more", { count: items.length })}
        </button>
      )}
      <p className="mm-cap" style={{ margin: 0 }}>{t("queue.keys")}</p>
    </section>
  );
}

/** PublishGate (design system §4.7): hasil cek dari SERVER; tombol aktif hanya bila item wajib terpenuhi. */
export function PublishGate({ check, busy, readOnly, onPublish }: { check: PublishCheck | null; busy: boolean; readOnly: boolean; onPublish: () => void }) {
  const { t } = useTranslation();
  if (readOnly) return null;
  return (
    <section className="mm-stack" aria-labelledby="pg-title" style={{ borderTop: "1px solid var(--border)", paddingTop: "var(--space-4)" }}>
      <h2 id="pg-title" className="sec-title">{t("publish.title")}</h2>
      <ul className="mm-checklist">
        {(check?.checks ?? []).map((c) => (
          <li key={c.id} data-ok={c.ok}>{c.ok ? <CheckCircle2 size={18} aria-hidden className="ok" /> : <TriangleAlert size={18} aria-hidden className="warn" />}
            <span>{c.label}{!c.ok && c.count > 0 && <span className="mm-cap"> ({t("publish.left", { count: c.count })})</span>}</span></li>
        ))}
      </ul>
      <div className="mm-row">
        <button type="button" className="mm-btn mm-btn--primary" disabled={!check?.ok || busy} onClick={onPublish}>{t("publish.button")}</button>
        <span className="mm-cap">{t("publish.hint")}</span>
      </div>
    </section>
  );
}
