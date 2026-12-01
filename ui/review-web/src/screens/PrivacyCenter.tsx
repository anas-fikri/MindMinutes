import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Download, FileJson, Fingerprint, History, Inbox, Mic, Pause, Play, Server, ShieldCheck, Trash2, UserX, Users } from "lucide-react";
import type {
  AccessEvent, ConsentPurpose, DataRequest, DataRequestKind, MySegment, PrivacyOverview, ReviewClient,
} from "../api";
import { Modal } from "../components/common";
import { DestructiveConfirm } from "../components/console";
import { formatTime } from "../review/queue";

/** PrivacyCenter (design system §4.9): hak subjek data swalayan. Semua aturan ditegakkan engine; layar ini hanya memicu & menampilkan. */
const PURPOSES: ConsentPurpose[] = ["recording", "voiceprint", "local_ai_summary"];
const KINDS: DataRequestKind[] = ["correction", "erasure", "restriction", "objection", "other"];

const dt = (iso: string | null) => (iso ? new Date(iso).toLocaleString("id-ID", { dateStyle: "medium", timeStyle: "short" }) : "—");
const d = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString("id-ID", { dateStyle: "medium" }) : "—");

function save(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function PrivacyCenter({ client, notify }: { client: ReviewClient; notify: (m: string) => void }) {
  const { t } = useTranslation();
  const [o, setO] = useState<PrivacyOverview | null>(null);
  const [confirm, setConfirm] = useState<{ kind: "withdraw"; purpose: ConsentPurpose } | { kind: "deleteVp" } | null>(null);
  const [busy, setBusy] = useState(false);
  const fail = useCallback((e: unknown) => notify(t("err.generic", { msg: e instanceof Error ? e.message : String(e) })), [notify, t]);

  useEffect(() => { client.privacy().then(setO, fail); }, [client, fail]);
  const run = async (fn: () => Promise<PrivacyOverview>, msg: string) => {
    setBusy(true);
    try { setO(await fn()); notify(msg); } catch (e) { fail(e); } finally { setBusy(false); setConfirm(null); }
  };

  if (!o) return <p className="mm-muted" aria-busy="true">{t("privacy.loading")}</p>;
  const vp = o.voiceprint;

  return (
    <div className="mm-stack privacy" style={{ gap: "var(--space-5)", maxWidth: 960, margin: "0 auto" }}>
      <header className="mm-stack" style={{ gap: "var(--space-2)" }}>
        <h1 className="mm-h page-title">{t("privacy.title")}</h1>
        <p className="mm-muted" style={{ margin: 0 }}>{t("privacy.intro")}</p>
        <span className="mm-badge" style={{ alignSelf: "flex-start" }}><Server size={16} aria-hidden />{t("privacy.processing")}</span>
      </header>

      {/* 1. Sidik suara */}
      <section className="panel privacy-card mm-stack" aria-labelledby="pc-vp">
        <h2 id="pc-vp" className="sec-title"><Fingerprint size={20} aria-hidden />{t("privacy.vp.title")}</h2>
        <p className="mm-cap" style={{ margin: 0 }}>{t("privacy.vp.desc")}</p>
        <p className="vp-status" data-testid="vp-status" style={{ margin: 0 }}>
          {!vp.enrolled ? t("privacy.vp.none") : vp.paused ? t("privacy.vp.paused") : t("privacy.vp.active", { date: d(vp.createdAt) })}
        </p>
        {vp.enrolled && (
          <p className="mm-cap" style={{ margin: 0 }}>{t("privacy.vp.lastUsed", { date: d(vp.lastUsedAt) })} · {t("privacy.vp.autoDelete", { date: d(vp.autoDeleteAt) })}</p>
        )}
        {vp.enrolled ? (
          <div className="mm-row">
            {vp.paused
              ? <button type="button" className="mm-btn mm-btn--secondary" disabled={busy} onClick={() => void run(() => client.resumeVoiceprint(), t("privacy.vp.resumedToast"))}><Play size={16} aria-hidden />{t("privacy.vp.resume")}</button>
              : <button type="button" className="mm-btn mm-btn--secondary" disabled={busy} onClick={() => void run(() => client.pauseVoiceprint(), t("privacy.vp.pausedToast"))}><Pause size={16} aria-hidden />{t("privacy.vp.pause")}</button>}
            {vp.enrollAvailable && <a className="mm-btn mm-btn--secondary" href="#/privasi/sidik-suara"><Mic size={16} aria-hidden />{t("privacy.vp.rerecord")}</a>}
            <button type="button" className="mm-btn mm-btn--danger" disabled={busy} onClick={() => setConfirm({ kind: "deleteVp" })}><Trash2 size={16} aria-hidden />{t("privacy.vp.delete")}</button>
          </div>
        ) : vp.enrollAvailable
          ? <a className="mm-btn mm-btn--primary" style={{ alignSelf: "flex-start" }} href="#/privasi/sidik-suara"><Mic size={16} aria-hidden />{t("privacy.vp.enroll")}</a>
          : <p className="mm-cap" style={{ margin: 0 }}>{t("privacy.vp.enrollLater")}</p>}
      </section>

      {/* 2. Persetujuan saya */}
      <section className="panel privacy-card mm-stack" aria-labelledby="pc-consent">
        <h2 id="pc-consent" className="sec-title"><ShieldCheck size={20} aria-hidden />{t("privacy.consent.title")}</h2>
        <p className="mm-cap" style={{ margin: 0 }}>{t("privacy.consent.desc")}</p>
        <ul className="consent-list">
          {PURPOSES.map((p) => {
            const st = o.standing[p];
            return (
              <li key={p} data-purpose={p}>
                <div className="mm-stack" style={{ gap: 2, minWidth: 0 }}>
                  <strong>{t(`privacy.consent.purpose.${p}`)}</strong>
                  <span className="mm-cap">{t(`privacy.consent.purposeDesc.${p}`)}</span>
                </div>
                <div className="mm-row">
                  <span className={`mm-status ${st === "granted" ? "mm-status--granted" : st === "not_granted" ? "mm-status--declined" : "mm-status--pending"}`}>
                    {t(`privacy.consent.state.${st}`)}
                  </span>
                  {st === "granted"
                    ? <button type="button" className="mm-btn mm-btn--secondary" disabled={busy} onClick={() => setConfirm({ kind: "withdraw", purpose: p })}>{t("privacy.consent.withdraw")}</button>
                    : p === "voiceprint"
                      ? <span className="mm-cap">{t("privacy.consent.vpGrantNote")}</span>
                      : <button type="button" className="mm-btn mm-btn--secondary" disabled={busy} onClick={() => void run(() => client.grantConsent(p), t("privacy.consent.grantedToast"))}>{t("privacy.consent.grant")}</button>}
                </div>
              </li>
            );
          })}
        </ul>
        <details className="mm-details">
          <summary>{t("privacy.consent.history")} ({o.consents.length})</summary>
          <div className="table-wrap" style={{ marginTop: "var(--space-3)" }} tabIndex={0} role="region" aria-label={t("privacy.consent.history")}>
            <table className="mom-table">
              <thead><tr>{["colPurpose", "colScope", "colDecision", "colChannel", "colDate", "colReceipt"].map((c) => <th key={c} scope="col">{t(`privacy.consent.${c}`)}</th>)}</tr></thead>
              <tbody>
                {o.consents.map((c) => (
                  <tr key={c.id}>
                    <td>{t(`privacy.consent.purpose.${c.purpose}`, { defaultValue: c.purpose })}</td>
                    <td>{c.scope === "standing" ? t("privacy.consent.standing") : c.meetingTitle ?? c.scope}</td>
                    <td>{t(c.granted ? "privacy.consent.granted" : "privacy.consent.declined")}{c.withdrawnAt && <span className="mm-cap"> · {t("privacy.consent.withdrawnAt", { date: d(c.withdrawnAt) })}</span>}</td>
                    <td>{t(`privacy.consent.channel.${c.channel}`, { defaultValue: c.channel })}</td>
                    <td className="mm-num">{dt(c.decidedAt)}</td>
                    <td><button type="button" className="mm-btn mm-btn--ghost btn-sm" aria-label={`${t("privacy.consent.receipt")} ${dt(c.decidedAt)}`}
                      onClick={async () => { try { save(await client.consentReceipt(c.id), `tanda-terima-${c.id}.json`); } catch (e) { fail(e); } }}>
                      <Download size={14} aria-hidden />{t("privacy.consent.receipt")}</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </section>

      {/* 3. Rapat tempat saya teridentifikasi */}
      <MeetingsCard client={client} overview={o} onChange={() => client.privacy().then(setO, fail)} notify={notify} fail={fail} />

      {/* 4. Unduh data saya */}
      <section className="panel privacy-card mm-stack" aria-labelledby="pc-export">
        <h2 id="pc-export" className="sec-title"><FileJson size={20} aria-hidden />{t("privacy.export.title")}</h2>
        <p className="mm-cap" style={{ margin: 0 }}>{t("privacy.export.desc")}</p>
        <button type="button" className="mm-btn mm-btn--secondary" style={{ alignSelf: "flex-start" }}
          onClick={async () => { try { save(await client.exportData(), `data-saya-${o.personId}.json`); notify(t("privacy.export.done")); } catch (e) { fail(e); } }}>
          <Download size={16} aria-hidden />{t("privacy.export.button")}</button>
      </section>

      {/* 5. Permintaan lain */}
      <RequestsCard client={client} overview={o} onCreated={(r) => setO({ ...o, requests: [r, ...o.requests] })} notify={notify} fail={fail} />

      {/* 6. Riwayat akses */}
      <AccessCard client={client} fail={fail} />

      <DestructiveConfirm open={confirm?.kind === "deleteVp"} busy={busy} title={t("privacy.vp.deleteTitle")} description={t("privacy.vp.deleteDesc")}
        confirmLabel={t("privacy.vp.deleteConfirm")} onCancel={() => setConfirm(null)}
        onConfirm={() => void run(() => client.deleteVoiceprint(), t("privacy.vp.deleted"))} />
      <Modal tone="privacy" open={confirm?.kind === "withdraw"} onOpenChange={(v) => { if (!v) setConfirm(null); }}
        title={confirm?.kind === "deleteVp" ? t("privacy.vp.deleteTitle") : confirm ? t("privacy.consent.withdrawTitle", { purpose: t(`privacy.consent.purpose.${confirm.purpose}`).toLowerCase() }) : ""}
        description={confirm?.kind === "deleteVp" ? t("privacy.vp.deleteDesc") : confirm ? t(`privacy.consent.withdrawDesc.${confirm.purpose}`) : ""}
        icon={confirm?.kind === "deleteVp" ? <Trash2 size={20} aria-hidden /> : <ShieldCheck size={20} aria-hidden />}>
        <div className="mm-choices">
          <button type="button" className="mm-btn mm-btn--secondary" onClick={() => setConfirm(null)}>{t("privacy.consent.cancel")}</button>
          <button type="button" className="mm-btn mm-btn--danger" disabled={busy} onClick={() => {
            if (confirm?.kind === "deleteVp") void run(() => client.deleteVoiceprint(), t("privacy.vp.deleted"));
            else if (confirm) void run(() => client.withdrawConsent(confirm.purpose), t("privacy.consent.withdrawn"));
          }}>{confirm?.kind === "deleteVp" ? t("privacy.vp.deleteConfirm") : t("privacy.consent.withdrawConfirm")}</button>
        </div>
      </Modal>
    </div>
  );
}

function MeetingsCard({ client, overview, onChange, notify, fail }: {
  client: ReviewClient; overview: PrivacyOverview; onChange: () => void; notify: (m: string) => void; fail: (e: unknown) => void;
}) {
  const { t } = useTranslation();
  const [open, setOpen] = useState<string | null>(null);
  const [segs, setSegs] = useState<MySegment[]>([]);
  const show = async (mid: string) => {
    if (open === mid) { setOpen(null); return; }
    try { setSegs(await client.mySegments(mid)); setOpen(mid); } catch (e) { fail(e); }
  };
  return (
    <section className="panel privacy-card mm-stack" aria-labelledby="pc-meet">
      <h2 id="pc-meet" className="sec-title"><Users size={20} aria-hidden />{t("privacy.meetings.title")}</h2>
      <p className="mm-cap" style={{ margin: 0 }}>{t("privacy.meetings.desc")}</p>
      {overview.meetings.length === 0 && <p className="mm-muted">{t("privacy.meetings.empty")}</p>}
      <ul className="meeting-list">
        {overview.meetings.map((m) => (
          <li key={m.meetingId} className="mm-stack" style={{ alignItems: "stretch" }}>
            <div className="mm-row" style={{ justifyContent: "space-between" }}>
              <div className="mm-stack" style={{ gap: 2, minWidth: 0 }}>
                <strong>{m.title}</strong>
                <span className="mm-cap">{d(m.startsAt)} · {t(`privacy.meetings.role.${m.role}`)} · {m.mySegments > 0
                  ? `${t("privacy.meetings.count", { count: m.mySegments })} (${Object.entries(m.bySource).map(([k, n]) => `${n} ${t(`privacy.meetings.source.${k}`, { defaultValue: k })}`).join(", ")})`
                  : t("privacy.meetings.count_zero")}{m.notMeReported > 0 && ` · ${t("privacy.meetings.reported", { count: m.notMeReported })}`}</span>
              </div>
              {m.mySegments > 0 && (
                <button type="button" className="mm-btn mm-btn--secondary" aria-expanded={open === m.meetingId} onClick={() => void show(m.meetingId)}>
                  {open === m.meetingId ? t("privacy.meetings.hide") : t("privacy.meetings.show")}</button>
              )}
            </div>
            {open === m.meetingId && (
              <ul className="my-segs" aria-label={`${t("privacy.meetings.show")}: ${m.title}`}>
                {segs.map((s) => (
                  <li key={s.id}>
                    <span className="mm-cap mm-num">{formatTime(s.start)}</span>
                    <span>{s.text}</span>
                    <button type="button" className="mm-btn mm-btn--ghost btn-sm" onClick={async () => {
                      try { await client.notMe(s.id); setSegs(segs.filter((x) => x.id !== s.id)); onChange(); notify(t("privacy.meetings.notMeDone")); } catch (e) { fail(e); }
                    }}><UserX size={14} aria-hidden />{t("privacy.meetings.notMe")}</button>
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

function RequestsCard({ client, overview, onCreated, notify, fail }: {
  client: ReviewClient; overview: PrivacyOverview; onCreated: (r: DataRequest) => void; notify: (m: string) => void; fail: (e: unknown) => void;
}) {
  const { t } = useTranslation();
  const [kind, setKind] = useState<DataRequestKind>("erasure");
  const [meetingId, setMeetingId] = useState("");
  const [details, setDetails] = useState("");
  const [sending, setSending] = useState(false);
  const now = Date.now();
  return (
    <section className="panel privacy-card mm-stack" aria-labelledby="pc-req">
      <h2 id="pc-req" className="sec-title"><Inbox size={20} aria-hidden />{t("privacy.request.title")}</h2>
      <p className="mm-cap" style={{ margin: 0 }}>{t("privacy.request.desc", { hours: overview.dsrSlaHours })}</p>
      <form className="mm-stack" onSubmit={async (e) => {
        e.preventDefault();
        setSending(true);
        try {
          const r = await client.createDataRequest({ kind, details, ...(meetingId ? { meetingId } : {}) });
          onCreated(r); setDetails(""); setMeetingId(""); notify(t("privacy.request.sent", { date: dt(r.dueAt) }));
        } catch (er) { fail(er); } finally { setSending(false); }
      }}>
        <div className="req-grid">
          <div className="mm-field"><label className="mm-field__label" htmlFor="req-kind">{t("privacy.request.kind")}</label>
            <select id="req-kind" className="mm-select" value={kind} onChange={(e) => setKind(e.target.value as DataRequestKind)}>
              {KINDS.map((k) => <option key={k} value={k}>{t(`privacy.request.kinds.${k}`)}</option>)}
            </select></div>
          <div className="mm-field"><label className="mm-field__label" htmlFor="req-meeting">{t("privacy.request.meeting")}</label>
            <select id="req-meeting" className="mm-select" value={meetingId} onChange={(e) => setMeetingId(e.target.value)}>
              <option value="">{t("privacy.request.noMeeting")}</option>
              {overview.meetings.map((m) => <option key={m.meetingId} value={m.meetingId}>{m.title}</option>)}
            </select></div>
        </div>
        <div className="mm-field">
          <label className="mm-field__label" htmlFor="req-details">{t("privacy.request.details")}</label>
          <textarea id="req-details" className="mm-textarea" value={details} onChange={(e) => setDetails(e.target.value)} maxLength={2000} aria-describedby="req-hint" />
          <span id="req-hint" className="mm-field__hint">{t("privacy.request.detailsHint")}</span>
        </div>
        <button type="submit" className="mm-btn mm-btn--primary" style={{ alignSelf: "flex-start" }} disabled={sending || details.trim().length < 10}>{t("privacy.request.submit")}</button>
      </form>
      <h3 className="sec-title">{t("privacy.request.list")}</h3>
      {overview.requests.length === 0 ? <p className="mm-muted" style={{ margin: 0 }}>{t("privacy.request.empty")}</p> : (
        <ul className="meeting-list" data-testid="dsr-list">
          {overview.requests.map((r) => {
            const left = Math.round((new Date(r.dueAt).getTime() - now) / 3600_000);
            const openish = r.status === "open" || r.status === "in_progress";
            return (
              <li key={r.id} className="mm-stack" style={{ alignItems: "stretch" }}>
                <div className="mm-row" style={{ justifyContent: "space-between" }}>
                  <strong>{t(`privacy.request.kinds.${r.kind}`)}{r.meetingTitle && <span className="mm-cap"> · {r.meetingTitle}</span>}</strong>
                  <span className={`mm-status ${r.status === "done" ? "mm-status--granted" : r.status === "rejected" ? "mm-status--declined" : "mm-status--pending"}`}>{t(`privacy.request.status.${r.status}`)}</span>
                </div>
                <span className="mm-cap">{r.details}</span>
                {openish
                  ? <span className={`mm-cap ${left < 0 ? "late" : ""}`}>{t("privacy.request.due", { date: dt(r.dueAt) })} · {left < 0 ? t("privacy.request.late") : t("privacy.request.left", { hours: left })}</span>
                  : r.resolution && <span className="mm-cap"><b>{t("privacy.request.answer")}:</b> {r.resolution}</span>}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

function AccessCard({ client, fail }: { client: ReviewClient; fail: (e: unknown) => void }) {
  const { t } = useTranslation();
  const [log, setLog] = useState<AccessEvent[] | null>(null);
  const load = async () => { try { setLog(await client.accessLog()); } catch (e) { fail(e); } };
  const what = (e: AccessEvent) => {
    const base = t(`privacy.access.actions.${e.action}`, { defaultValue: e.action });
    const { start, end } = e.detail as { start?: number; end?: number };
    return start !== undefined && end !== undefined ? `${base} (${t("privacy.access.seconds", { start, end })})` : base;
  };
  return (
    <section className="panel privacy-card mm-stack" aria-labelledby="pc-acc">
      <h2 id="pc-acc" className="sec-title"><History size={20} aria-hidden />{t("privacy.access.title")}</h2>
      <p className="mm-cap" style={{ margin: 0 }}>{t("privacy.access.desc")}</p>
      {log === null ? (
        <button type="button" className="mm-btn mm-btn--secondary" style={{ alignSelf: "flex-start" }} onClick={() => void load()}>{t("privacy.access.load")}</button>
      ) : log.length === 0 ? <p className="mm-muted" style={{ margin: 0 }}>{t("privacy.access.empty")}</p> : (
        <div className="table-wrap" tabIndex={0} role="region" aria-label={t("privacy.access.title")}>
          <table className="mom-table" data-testid="access-log">
            <thead><tr>{["colWhen", "colWho", "colWhat", "colMeeting"].map((c) => <th key={c} scope="col">{t(`privacy.access.${c}`)}</th>)}</tr></thead>
            <tbody>{log.map((e, i) => <tr key={i}><td className="mm-num">{dt(e.at)}</td><td>{e.actor}</td><td>{what(e)}</td><td>{e.meetingTitle ?? "—"}</td></tr>)}</tbody>
          </table>
        </div>
      )}
    </section>
  );
}
