import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Play } from "lucide-react";
import type { Candidate, CandidatePatch, ReviewParticipant } from "../api/types";
import { formatDate } from "../review/queue";

/** CandidateCard (design system §4.15): kandidat aturan SELALU bergaya saran + alasan, sampai dikonfirmasi manusia. */
export function CandidateCard({ c, participants, focused, readOnly, onPatch, onPlaySource }: {
  c: Candidate; participants: ReviewParticipant[]; focused: boolean; readOnly: boolean;
  onPatch: (patch: CandidatePatch) => Promise<void>; onPlaySource?: () => void;
}) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState(false);
  const [quote, setQuote] = useState(c.quote);
  const [err, setErr] = useState<string | null>(null);
  const variant = c.status === "confirmed" ? "mm-card--confirmed" : c.status === "dismissed" ? "mm-card--dismissed" : c.origin === "bookmark" ? "mm-card--marked" : "mm-card--suggest";
  // Pilihan PIC dipegang lokal: klik "Konfirmasi" tepat setelah memilih PIC tidak boleh kalah balapan dengan PATCH sebelumnya.
  const [ownerId, setOwnerId] = useState(c.ownerParticipantId ?? "");
  useEffect(() => { setOwnerId(c.ownerParticipantId ?? ""); }, [c.ownerParticipantId]);

  const confirm = async () => {
    if (c.kind === "action" && !ownerId) { setErr(t("cand.needPic")); return; }
    setErr(null);
    await onPatch(c.kind === "action" && ownerId !== (c.ownerParticipantId ?? "") ? { ownerParticipantId: ownerId, status: "confirmed" } : { status: "confirmed" });
  };

  return (
    <article className={`mm-card ${variant}`} id={`cand-${c.id}`} data-focused={focused} tabIndex={-1}
      aria-label={`${t(`cand.${c.kind}`)}, ${t(`cand.${c.status}`)}: ${c.quote}`}>
      <div className="mm-row" style={{ justifyContent: "space-between" }}>
        <span className="mm-tag">{t(`cand.origins.${c.origin}`)}</span>
        <span className={`mm-status ${c.status === "confirmed" ? "mm-status--granted" : c.status === "dismissed" ? "mm-status--declined" : "mm-status--pending"}`}>
          {t(`cand.${c.status}`)}
        </span>
      </div>
      {editing ? (
        <form className="mm-stack" onSubmit={async (e) => { e.preventDefault(); await onPatch({ quote }); setEditing(false); }}>
          <textarea className="mm-textarea mm-textarea--sm" aria-label={t("cand.edit")} value={quote} onChange={(e) => setQuote(e.target.value)} autoFocus />
          <div className="mm-row"><button type="submit" className="mm-btn mm-btn--primary">{t("cand.save")}</button>
            <button type="button" className="mm-btn mm-btn--ghost" onClick={() => { setQuote(c.quote); setEditing(false); }}>{t("review.cancel")}</button></div>
        </form>
      ) : <p className="mm-card__quote">{c.quote}</p>}

      {c.kind === "action" && (
        <div className="mm-attr">
          <label className="mm-row" style={{ gap: 6 }}>
            <span>{t("cand.pic")}</span>
            <select className="mm-select" value={ownerId} disabled={readOnly || c.status === "dismissed"} aria-label={`${t("cand.pic")}: ${c.quote.slice(0, 40)}`}
              onChange={(e) => { setOwnerId(e.target.value); setErr(null); void onPatch(e.target.value ? { ownerParticipantId: e.target.value } : { clearOwner: true }); }}>
              <option value="">{t("cand.noPic")}</option>
              {participants.map((p) => <option key={p.id} value={p.id}>{p.displayName}</option>)}
            </select>
            {c.ownerSource && c.ownerSource !== "manual" && c.status !== "confirmed" && <span className="mm-cap">({c.ownerSource === "speaker" ? "pembicara" : "disebut namanya"})</span>}
          </label>
          <label className="mm-row" style={{ gap: 6 }}>
            <span>{t("cand.due")}</span>
            <input type="date" className="mm-input mm-input--date" value={c.dueDate ?? ""} disabled={readOnly || c.status === "dismissed"} aria-label={`${t("cand.due")}: ${c.quote.slice(0, 40)}`}
              onChange={(e) => void onPatch(e.target.value ? { dueDate: e.target.value } : { clearDue: true })} />
            <span className="mm-cap">{formatDate(c.dueDate)}</span>
          </label>
        </div>
      )}
      <p className="mm-reason" style={{ margin: 0 }}>{t("cand.reason")}: {c.matchedRules.map((r, i) => <span key={i}>{i > 0 && ", "}<b>{r}</b></span>)}</p>
      {err && <p role="alert" className="mm-cap" style={{ color: "var(--danger)", margin: 0 }}>{err}</p>}
      {!readOnly && (
        <div className="mm-row">
          {c.status === "dismissed" ? (
            <button type="button" className="mm-btn mm-btn--ghost btn-sm" onClick={() => void onPatch({ status: "suggested" })}>{t("cand.restore")}</button>
          ) : (<>
            {c.status !== "confirmed" && <button type="button" className="mm-btn mm-btn--primary btn-sm" onClick={() => void confirm()}>{t("cand.confirm")}</button>}
            <button type="button" className="mm-btn mm-btn--secondary btn-sm" onClick={() => setEditing(true)}>{t("cand.edit")}</button>
            <button type="button" className="mm-btn mm-btn--ghost btn-sm" onClick={() => void onPatch({ status: "dismissed" })}>{t("cand.dismiss")}</button>
          </>)}
          {onPlaySource && <button type="button" className="mm-btn mm-btn--ghost btn-sm" style={{ marginLeft: "auto" }} onClick={onPlaySource}><Play size={14} aria-hidden />{t("cand.source")}</button>}
        </div>
      )}
    </article>
  );
}
