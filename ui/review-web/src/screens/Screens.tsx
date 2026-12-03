import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ArrowLeft } from "lucide-react";
import { ApiError, readToken, type MeetingSummary, type Minutes, type MinutesVersion, type ReviewClient } from "../api";
import { formatDate } from "../review/queue";
import { Meta, Modal } from "../components/common";

export function MeetingList({ client, onOpen, onView }: { client: ReviewClient; onOpen: (id: string) => void; onView: (id: string) => void }) {
  const { t } = useTranslation();
  const [items, setItems] = useState<MeetingSummary[] | null>(null);
  useEffect(() => { void client.listMeetings().then(setItems); }, [client]);
  if (!items) return <p className="mm-muted" aria-busy="true">…</p>;
  const groups: Array<[string, MeetingSummary[]]> = [
    ["list.needsReview", items.filter((m) => m.status === "ready_for_review")],
    ["list.processing", items.filter((m) => m.status === "processing")],
    ["list.failed", items.filter((m) => m.status === "failed")],
    ["list.published", items.filter((m) => m.status === "published")],
  ];
  return (
    <div className="mm-stack" style={{ gap: "var(--space-6)", maxWidth: 1040 }}>
      <h1 className="page-title">{t("list.title")}</h1>
      {items.length === 0 && <p className="mm-muted">{t("list.empty")}</p>}
      {groups.filter(([, g]) => g.length).map(([label, g]) => (
        <section key={label} className="mm-stack" style={{ gap: "var(--space-2)" }} aria-labelledby={`g-${label}`}>
          <h2 id={`g-${label}`} className="sec-title">{t(label)} <span className="mm-cap mm-num">{g.length}</span></h2>
          <ul className="rows">
            {g.map((m) => (
              <li key={m.id}>
                <div className="row-main">
                  <span className="row-title">{m.title}</span>
                  <Meta><span>{formatDate(m.startsAt)}</span><span>{m.roomName}</span>{m.mode === "manual_notes" && <span>{t("list.manual")}</span>}</Meta>
                </div>
                <div className="mm-row">
                  {m.status === "ready_for_review" && m.pendingItems > 0 && <span className="mm-badge mm-badge--warning">{t("list.pending", { count: m.pendingItems })}</span>}
                  {m.status === "ready_for_review" && <button type="button" className="mm-btn mm-btn--primary" onClick={() => onOpen(m.id)}>{t("list.open")}</button>}
                  {m.status === "published" && <button type="button" className="mm-btn mm-btn--secondary" onClick={() => onView(m.id)}>{t("list.view")}</button>}
                </div>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

export function MinutesView({ client, meetingId, onBack, onReopened }: { client: ReviewClient; meetingId: string; onBack: () => void; onReopened: () => void }) {
  const { t } = useTranslation();
  const [mom, setMom] = useState<Minutes | null>(null);
  const [versions, setVersions] = useState<MinutesVersion[]>([]);
  const [err, setErr] = useState<string | null>(null); // notulen gagal dimuat: tidak ada yang bisa ditampilkan
  const [actionErr, setActionErr] = useState<string | null>(null); // riwayat/koreksi gagal: notulen tetap tampil
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const msg = (e: unknown) => (e instanceof ApiError ? e.message : String(e));
  const seq = useRef(0); // ganti versi cepat: hanya respons terakhir yang diterapkan
  const load = useCallback((version?: number) => {
    const my = ++seq.current;
    setActionErr(null);
    client.minutes(meetingId, version).then((m) => { if (my === seq.current) setMom(m); }, (e: unknown) => { if (my === seq.current) setActionErr(msg(e)); });
    client.minutesVersions(meetingId).then((v) => { if (my === seq.current) setVersions(v); }, (e: unknown) => { if (my === seq.current) setActionErr(msg(e)); });
  }, [client, meetingId]);
  useEffect(() => {
    const my = ++seq.current;
    client.minutes(meetingId).then((m) => { if (my === seq.current) setMom(m); }, (e: unknown) => { if (my === seq.current) setErr(msg(e)); });
    client.minutesVersions(meetingId).then((v) => { if (my === seq.current) setVersions(v); }, (e: unknown) => { if (my === seq.current) setActionErr(msg(e)); });
  }, [client, meetingId]);
  if (err) return <p role="alert" className="mm-banner mm-banner--err">{err}</p>;
  if (!mom) return <p className="mm-muted" aria-busy="true">…</p>;
  const s = mom.snapshot;
  const latest = versions[0]?.version ?? mom.version;
  const reopen = async () => {
    setBusy(true);
    try { await client.reopen(meetingId); onReopened(); } catch (e) { setActionErr(msg(e)); } finally { setBusy(false); setConfirm(false); }
  };
  return (
    <article className="mm-stack minutes" style={{ gap: "var(--space-2)" }} aria-labelledby="mom-h">
      <button type="button" className="mm-btn mm-btn--ghost back" onClick={onBack}><ArrowLeft size={16} aria-hidden />{t("mom.back")}</button>
      <header className="page-head">
        <h1 id="mom-h" className="page-title">{s.title}</h1>
        <Meta><span>{formatDate(s.startsAt)}</span><span>{s.roomName}</span></Meta>
        <Meta>{t("mom.publishedBy", { who: s.publishedBy, when: new Date(mom.publishedAt).toLocaleString("id-ID"), v: mom.version })}</Meta>
        <Meta>{t("mom.participants", { names: s.participants.join(", ") })}</Meta>
      </header>
      {actionErr && <p className="mm-banner mm-banner--err" role="alert">{actionErr}</p>}
      {mom.version < latest && (
        <p className="mm-banner mm-banner--warn" role="status">{t("correction.oldVersion", { v: mom.version, latest })}{" "}
          <button type="button" className="linkish" onClick={() => void load()}>{t("correction.showLatest")}</button></p>
      )}
      {s.correctionNote && <p className="mm-banner mm-banner--info" data-testid="correction-note">{t("correction.noteShown", { prev: s.previousVersion, note: s.correctionNote })}</p>}
      <div className="mm-row">
        {client.mode === "http" && !readToken() ? (["pdf", "docx"] as const).map((f) => (
          // Tautan GET biasa: browser mengunduh dengan cookie sesi (satu origin); nama berkas dari Content-Disposition engine.
          <a key={f} className="mm-btn mm-btn--secondary btn-sm" href={`/v1/review/meetings/${encodeURIComponent(meetingId)}/minutes/export?format=${f}&version=${mom.version}`}
            download>{t(`mom.export.${f}`, { v: mom.version })}</a>
        )) : <span className="mm-cap">{t(client.mode === "http" ? "mom.export.token" : "mom.export.demo")}</span>}
        {mom.canReopen && mom.version === latest && (
          <button type="button" className="mm-btn mm-btn--ghost btn-sm" onClick={() => setConfirm(true)}>{t("correction.open")}</button>
        )}
      </div>
      {s.agenda.length > 0 && <section className="sec"><h2 className="sec-title">{t("review.agenda")}</h2><ul>{s.agenda.map((a, i) => <li key={i}>{a}</li>)}</ul></section>}
      <section className="sec"><h2 className="sec-title">{t("review.decisions")}</h2>
        {s.decisions.length ? <ol>{s.decisions.map((d, i) => <li key={i}>{d.text}</li>)}</ol> : <p className="mm-muted">{t("mom.noDecisions")}</p>}</section>
      <section className="sec"><h2 className="sec-title">{t("review.actions")}</h2>
        {s.actions.length ? (
          <div className="table-wrap" tabIndex={0} role="region" aria-label={t("review.actions")}><table className="mom-table">
            <thead><tr><th scope="col">{t("mom.task")}</th><th scope="col">{t("mom.owner")}</th><th scope="col">{t("mom.due")}</th></tr></thead>
            <tbody>{s.actions.map((a, i) => <tr key={i}><td>{a.text}</td><td>{a.owner ?? "—"}</td><td className="mm-num">{formatDate(a.due)}</td></tr>)}</tbody>
          </table></div>
        ) : <p className="mm-muted">{t("mom.noActions")}</p>}
      </section>
      {s.notes && <section className="sec"><h2 className="sec-title">{t("review.notes")}</h2><p style={{ whiteSpace: "pre-wrap" }}>{s.notes}</p></section>}
      {versions.length > 1 && (
        <section className="sec" aria-labelledby="ver-h">
          <h2 id="ver-h" className="sec-title">{t("correction.history")}</h2>
          <ul className="rows" data-testid="versions">
            {versions.map((v) => (
              <li key={v.version}>
                <div className="row-main">
                  <span className="row-title">{t("correction.versionLabel", { v: v.version })}</span>
                  <Meta><span>{new Date(v.publishedAt).toLocaleString("id-ID", { dateStyle: "medium", timeStyle: "short" })}</span><span>{v.publishedBy}</span></Meta>
                  {v.correctionNote && <span className="mm-cap">{v.correctionNote}</span>}
                </div>
                {v.version === mom.version
                  ? <span className="mm-cap" aria-current="true">{t("correction.viewing")}</span>
                  : <button type="button" className="mm-btn mm-btn--ghost btn-sm" onClick={() => void load(v.version)}>{t("correction.view", { v: v.version })}</button>}
              </li>
            ))}
          </ul>
        </section>
      )}
      <Modal open={confirm} onOpenChange={setConfirm} title={t("correction.openTitle")} description={t("correction.openDesc", { v: mom.version, next: mom.version + 1 })}>
        <div className="mm-choices">
          <button type="button" className="mm-btn mm-btn--secondary" onClick={() => setConfirm(false)}>{t("publish.cancel")}</button>
          <button type="button" className="mm-btn mm-btn--primary" disabled={busy} onClick={() => void reopen()}>{t("correction.openConfirm")}</button>
        </div>
      </Modal>
    </article>
  );
}
