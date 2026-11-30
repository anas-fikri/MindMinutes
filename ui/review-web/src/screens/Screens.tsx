import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ArrowLeft, Calendar, Gavel, KeyRound, ListChecks, LogIn, User } from "lucide-react";
import { ApiError, type AuthConfig, type MeetingSummary, type Minutes, type ReviewClient } from "../api";
import { formatDate } from "../review/queue";

/** Masuk: SSO perusahaan (produksi). Formulir token hanya bila engine mengizinkannya (dev/PoC tanpa IdP). */
export function LoginScreen({ config, loginError, tokenError, onToken }: {
  config: AuthConfig | null; loginError: string | null; tokenError: boolean; onToken: (t: string) => void;
}) {
  const { t } = useTranslation();
  const [token, setToken] = useState("");
  const errKey = loginError ? `login.errors.${loginError}` : null;
  const sso = () => {
    const ret = `/${location.hash || "#/"}`;
    location.assign(`/auth/login?return_to=${encodeURIComponent(ret)}`);
  };
  return (
    <section className="panel mm-stack" style={{ maxWidth: 520, margin: "var(--space-9) auto" }} aria-labelledby="login-title">
      <h1 id="login-title" className="mm-h page-title">{t("login.title")}</h1>
      {errKey && <p role="alert" className="banner banner--err">{t(errKey, { defaultValue: t("login.errors.default") })}</p>}
      {config?.oidc && (<>
        <p className="mm-muted" style={{ margin: 0 }}>{t("login.desc")}</p>
        <button type="button" className="mm-btn mm-btn--primary" onClick={sso}><LogIn size={16} aria-hidden />{t("login.sso")}</button>
      </>)}
      {config?.userTokens && (
        <form className="mm-stack" onSubmit={(e) => { e.preventDefault(); onToken(token.trim()); }} aria-labelledby="dev-title">
          <h2 id="dev-title" className="sec-title"><KeyRound size={18} aria-hidden />{t("login.devTitle")}</h2>
          <p className="mm-cap" style={{ margin: 0 }}>{t("login.desc_dev")}</p>
          <label className="mm-stack" style={{ gap: 4 }}><span className="mm-cap">{t("login.token")}</span>
            <input className="mm-input" type="password" autoComplete="off" value={token} onChange={(e) => setToken(e.target.value)} /></label>
          {tokenError && <p role="alert" className="banner banner--err">{t("login.invalid")}</p>}
          <button type="submit" className="mm-btn mm-btn--secondary" disabled={!token.trim()}>{t("login.submit")}</button>
        </form>
      )}
      {config && !config.oidc && !config.userTokens && <p className="banner banner--err">{t("login.none")}</p>}
    </section>
  );
}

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
    <div className="mm-stack" style={{ gap: "var(--space-6)" }}>
      <h1 className="mm-h page-title">{t("list.title")}</h1>
      {items.length === 0 && <p className="mm-muted">{t("list.empty")}</p>}
      {groups.filter(([, g]) => g.length).map(([label, g]) => (
        <section key={label} className="mm-stack" aria-labelledby={`g-${label}`}>
          <h2 id={`g-${label}`} className="mm-h">{t(label)}</h2>
          <ul className="meeting-list">
            {g.map((m) => (
              <li key={m.id}>
                <div className="mm-stack" style={{ gap: 2, minWidth: 0 }}>
                  <strong>{m.title}</strong>
                  <span className="mm-cap"><Calendar size={14} aria-hidden /> {formatDate(m.startsAt)} · {m.roomName}{m.mode === "manual_notes" ? ` · ${t("list.manual")}` : ""}</span>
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

export function MinutesView({ client, meetingId, onBack }: { client: ReviewClient; meetingId: string; onBack: () => void }) {
  const { t } = useTranslation();
  const [mom, setMom] = useState<Minutes | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { client.minutes(meetingId).then(setMom, (e: unknown) => setErr(e instanceof ApiError ? e.message : String(e))); }, [client, meetingId]);
  if (err) return <p role="alert" className="banner banner--err">{err}</p>;
  if (!mom) return <p className="mm-muted" aria-busy="true">…</p>;
  const s = mom.snapshot;
  return (
    <article className="panel mm-stack minutes" style={{ maxWidth: 860, margin: "0 auto", gap: "var(--space-5)" }} aria-labelledby="mom-h">
      <button type="button" className="mm-btn mm-btn--ghost" style={{ alignSelf: "flex-start", paddingLeft: 0 }} onClick={onBack}><ArrowLeft size={16} aria-hidden />{t("mom.back")}</button>
      <header className="mm-stack" style={{ gap: 4 }}>
        <h1 id="mom-h" className="mm-h page-title">{s.title}</h1>
        <span className="mm-cap">{formatDate(s.startsAt)} · {s.roomName}</span>
        <span className="mm-cap">{t("mom.publishedBy", { who: s.publishedBy, when: new Date(mom.publishedAt).toLocaleString("id-ID"), v: mom.version })}</span>
        <span className="mm-cap">Peserta: {s.participants.join(", ")}</span>
      </header>
      {s.agenda.length > 0 && <section><h2 className="sec-title">{t("review.agenda")}</h2><ul>{s.agenda.map((a, i) => <li key={i}>{a}</li>)}</ul></section>}
      <section><h2 className="sec-title"><Gavel size={18} aria-hidden />{t("review.decisions")}</h2>
        {s.decisions.length ? <ol>{s.decisions.map((d, i) => <li key={i}>{d.text}</li>)}</ol> : <p className="mm-muted">{t("mom.noDecisions")}</p>}</section>
      <section><h2 className="sec-title"><ListChecks size={18} aria-hidden />{t("review.actions")}</h2>
        {s.actions.length ? (
          <div className="table-wrap" tabIndex={0} role="region" aria-label={t("review.actions")}><table className="mom-table">
            <thead><tr><th scope="col">{t("mom.task")}</th><th scope="col">{t("mom.owner")}</th><th scope="col">{t("mom.due")}</th></tr></thead>
            <tbody>{s.actions.map((a, i) => <tr key={i}><td>{a.text}</td><td><User size={14} aria-hidden /> {a.owner ?? "—"}</td><td className="mm-num">{formatDate(a.due)}</td></tr>)}</tbody>
          </table></div>
        ) : <p className="mm-muted">{t("mom.noActions")}</p>}
      </section>
      {s.notes && <section><h2 className="sec-title">{t("review.notes")}</h2><p style={{ whiteSpace: "pre-wrap" }}>{s.notes}</p></section>}
    </article>
  );
}
