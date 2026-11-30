import { Fragment, useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { CheckCircle2, Mail, ShieldAlert, ShieldCheck } from "lucide-react";
import type { AuditPage, AuditVerify, DpoSummary, DsrItem, ReviewClient } from "../api";
import { Section, SlaBadge, SubNav, useErrorText } from "../components/console";

const dt = (iso: string | null) => (iso ? new Date(iso).toLocaleString("id-ID", { dateStyle: "medium", timeStyle: "short" }) : "—");

/** Konsol DPO (design system §4.21–4.22). Engine menegakkan peran `dpo`; admin tidak melihat halaman ini. */
export function DpoConsole({ client, section, notify }: { client: ReviewClient; section: "requests" | "audit"; notify: (m: string) => void }) {
  const { t } = useTranslation();
  return (
    <div className="mm-stack console" style={{ gap: "var(--space-5)" }}>
      <header className="mm-stack" style={{ gap: "var(--space-2)" }}>
        <h1 className="mm-h page-title">{t("dpo.title")}</h1>
        <p className="mm-muted" style={{ margin: 0 }}>{t("dpo.intro")}</p>
      </header>
      <SubNav label={t("dpo.title")} current={section === "audit" ? "#/dpo/audit" : "#/dpo"}
        items={[{ href: "#/dpo", label: t("dpo.navRequests") }, { href: "#/dpo/audit", label: t("dpo.navAudit") }]} />
      {section === "audit" ? <AuditView client={client} /> : <RequestsView client={client} notify={notify} />}
    </div>
  );
}

function RequestsView({ client, notify }: { client: ReviewClient; notify: (m: string) => void }) {
  const { t } = useTranslation();
  const errText = useErrorText("dpo.errors");
  const [summary, setSummary] = useState<DpoSummary | null>(null);
  const [filter, setFilter] = useState<"active" | "closed" | "all">("active");
  const [items, setItems] = useState<DsrItem[] | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const load = useCallback(async () => {
    const [s, r] = await Promise.all([client.dpoSummary(), client.dpoRequests(filter)]);
    setSummary(s); setItems(r);
  }, [client, filter]);
  useEffect(() => { void load(); }, [load]);

  const stats: Array<[keyof DpoSummary, string, string | undefined]> = [
    ["overdue", t("dpo.stats.overdue"), "danger"], ["dueSoon", t("dpo.stats.dueSoon"), "warning"], ["open", t("dpo.stats.open"), undefined], ["inProgress", t("dpo.stats.inProgress"), undefined],
  ];
  return (
    <div className="mm-stack" style={{ gap: "var(--space-4)" }}>
      {summary && (
        <div className="mm-stats" data-testid="dpo-stats">
          {stats.map(([k, label, tone]) => (
            <div key={k} className="mm-stat" data-tone={summary[k] > 0 ? tone : undefined}><b>{summary[k]}</b><span className="mm-cap">{label}</span></div>
          ))}
        </div>
      )}
      <div className="mm-row" role="group" aria-label={t("dpo.filter")}>
        <span className="mm-cap">{t("dpo.filter")}:</span>
        {(["active", "closed", "all"] as const).map((f) => (
          <button key={f} type="button" className={`mm-btn ${filter === f ? "mm-btn--primary" : "mm-btn--ghost"} btn-sm`} aria-pressed={filter === f}
            onClick={() => { setFilter(f); setOpen(null); }}>{t(`dpo.f${f[0]!.toUpperCase()}${f.slice(1)}`)}</button>
        ))}
      </div>
      {items && items.length === 0 && <p className="mm-muted">{t("dpo.empty")}</p>}
      {items && items.length > 0 && (
        <div className="mm-table-wrap" tabIndex={0} role="region" aria-label={t("dpo.navRequests")}>
          <table className="mm-table" data-testid="dsr-queue">
            <thead><tr>{["colKind", "colPerson", "colMeeting", "colDue", "colStatus", "colAction"].map((c) => <th key={c} scope="col">{t(`dpo.${c}`)}</th>)}</tr></thead>
            <tbody>
              {items.map((r) => (<Fragment key={r.id}>
                <tr data-id={r.id}>
                  <td>{t(`privacy.request.kinds.${r.kind}`)}</td>
                  <td>{r.personName}</td>
                  <td>{r.meetingTitle ?? "—"}</td>
                  <td><SlaBadge dueAt={r.dueAt} status={r.status} resolvedAt={r.resolvedAt} /></td>
                  <td><span className={`mm-status ${r.status === "done" ? "mm-status--granted" : r.status === "rejected" ? "mm-status--declined" : "mm-status--pending"}`}>{t(`privacy.request.status.${r.status}`)}</span></td>
                  <td><button type="button" className="mm-btn mm-btn--secondary btn-sm" aria-expanded={open === r.id} aria-controls={`dsr-${r.id}`}
                    onClick={() => setOpen(open === r.id ? null : r.id)}>{open === r.id ? t("dpo.close") : t("dpo.open")}</button></td>
                </tr>
                {open === r.id && (
                  <tr className="detail-row"><td colSpan={6} id={`dsr-${r.id}`}>
                    <DsrDetail item={r} onSave={async (status, resolution) => {
                      try { await client.dpoUpdateRequest(r.id, { status, resolution }); notify(t("dpo.updated")); setOpen(null); await load(); }
                      catch (e) { notify(errText(e)); throw e; }
                    }} />
                  </td></tr>
                )}
              </Fragment>))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function DsrDetail({ item, onSave }: { item: DsrItem; onSave: (s: "in_progress" | "done" | "rejected", resolution: string) => Promise<void> }) {
  const { t } = useTranslation();
  const [text, setText] = useState(item.resolution);
  const [busy, setBusy] = useState(false);
  const closed = item.status === "done" || item.status === "rejected";
  const enough = text.trim().length >= 10;
  const act = async (s: "in_progress" | "done" | "rejected") => { setBusy(true); try { await onSave(s, text); } catch { /* sudah diberi tahu */ } finally { setBusy(false); } };
  return (
    <div className="mm-stack dsr-detail" style={{ gap: "var(--space-3)" }}>
      <h3 className="sec-title" style={{ margin: 0 }}>{t("dpo.detailTitle", { name: item.personName })}</h3>
      <p style={{ margin: 0, whiteSpace: "pre-wrap" }}>{item.details}</p>
      <p className="mm-cap" style={{ margin: 0 }}>{t("dpo.submitted", { date: dt(item.createdAt), due: dt(item.dueAt) })}
        {item.personEmail && <> · <Mail size={14} aria-hidden /> {t("dpo.contact")}: <a href={`mailto:${item.personEmail}`}>{item.personEmail}</a></>}</p>
      {closed ? (
        <p className="mm-banner mm-banner--ok"><CheckCircle2 size={18} aria-hidden />{item.resolution}</p>
      ) : (<>
        <div className="mm-field">
          <label className="mm-field__label" htmlFor={`res-in-${item.id}`}>{t("dpo.resolution")}</label>
          <textarea id={`res-in-${item.id}`} className="mm-textarea" value={text} onChange={(e) => setText(e.target.value)} maxLength={2000} aria-describedby={`res-${item.id}`} />
          <span id={`res-${item.id}`} className="mm-field__hint">{t("dpo.resolutionHint")}</span>
        </div>
        <div className="mm-row">
          {item.status === "open" && <button type="button" className="mm-btn mm-btn--secondary" disabled={busy} onClick={() => void act("in_progress")}>{t("dpo.start")}</button>}
          <button type="button" className="mm-btn mm-btn--primary" disabled={busy || !enough} onClick={() => void act("done")}>{t("dpo.done")}</button>
          <button type="button" className="mm-btn mm-btn--ghost" disabled={busy || !enough} onClick={() => void act("rejected")}>{t("dpo.reject")}</button>
        </div>
      </>)}
    </div>
  );
}

function AuditView({ client }: { client: ReviewClient }) {
  const { t } = useTranslation();
  const [actions, setActions] = useState<string[]>([]);
  const [action, setAction] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState<AuditPage | null>(null);
  const [verify, setVerify] = useState<AuditVerify | null>(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(async (append = false, before: number | null = null) => {
    const p = await client.dpoAudit({ action, q, before, limit: 25 });
    setPage((old) => (append && old ? { items: [...old.items, ...p.items], nextBefore: p.nextBefore } : p));
  }, [client, action, q]);
  useEffect(() => { void client.dpoAuditActions().then(setActions); }, [client]);
  useEffect(() => { void load(); }, [load]);
  const label = (a: string) => t(`privacy.access.actions.${a}`, { defaultValue: a });

  return (
    <Section id="audit-title" title={t("dpo.auditTitle")} intro={t("dpo.auditIntro")}>
      <div className="mm-row" style={{ alignItems: "flex-end" }}>
        <div className="mm-field" style={{ minWidth: 220 }}>
          <label className="mm-field__label" htmlFor="audit-action">{t("dpo.action")}</label>
          <select id="audit-action" className="mm-select" value={action} onChange={(e) => setAction(e.target.value)}>
            <option value="">{t("dpo.allActions")}</option>
            {actions.map((a) => <option key={a} value={a}>{label(a)} ({a})</option>)}
          </select>
        </div>
        <form className="mm-row" style={{ alignItems: "flex-end" }} onSubmit={(e) => { e.preventDefault(); setQ(String(new FormData(e.currentTarget).get("q") ?? "")); }}>
          <label className="mm-field"><span className="mm-field__label">{t("dpo.search")}</span><input name="q" className="mm-input" defaultValue={q} /></label>
          <button type="submit" className="mm-btn mm-btn--secondary">{t("dpo.apply")}</button>
        </form>
        <button type="button" className="mm-btn mm-btn--secondary" disabled={busy} style={{ marginLeft: "auto" }}
          onClick={async () => { setBusy(true); try { setVerify(await client.dpoAuditVerify()); } finally { setBusy(false); } }}>
          <ShieldCheck size={16} aria-hidden />{t("dpo.verify")}</button>
      </div>
      {verify && (verify.ok
        ? <p className="mm-banner mm-banner--ok" role="status"><ShieldCheck size={18} aria-hidden />{t("dpo.verifyOk", { count: verify.count.toLocaleString("id-ID") })}</p>
        : <p className="mm-banner mm-banner--err" role="alert"><ShieldAlert size={18} aria-hidden />{t("dpo.verifyBad", { id: verify.brokenAt })}</p>)}
      {page && (page.items.length === 0 ? <p className="mm-muted">{t("console.empty")}</p> : (
        <div className="mm-table-wrap" tabIndex={0} role="region" aria-label={t("dpo.auditTitle")}>
          <table className="mm-table" data-testid="audit-table">
            <thead><tr>{["colWhen", "colWho", "colWhat", "colObject", "colDetail"].map((c) => <th key={c} scope="col">{t(`dpo.${c}`)}</th>)}</tr></thead>
            <tbody>
              {page.items.map((e) => (
                <tr key={e.id}>
                  <td className="mm-num">{dt(e.at)}</td>
                  <td>{e.actorLabel}</td>
                  <td>{label(e.action)}</td>
                  <td><code>{e.resource}</code></td>
                  <td><code>{Object.entries(e.detail).map(([k, v]) => `${k}=${typeof v === "object" ? JSON.stringify(v) : String(v)}`).join(" ")}</code></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
      {page?.nextBefore && (
        <button type="button" className="mm-btn mm-btn--secondary" style={{ alignSelf: "flex-start" }} onClick={() => void load(true, page.nextBefore)}>{t("console.loadMore")}</button>
      )}
    </Section>
  );
}
