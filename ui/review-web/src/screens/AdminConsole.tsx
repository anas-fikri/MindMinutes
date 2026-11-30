import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Plus, Tablet, Trash2, X } from "lucide-react";
import type { AdminSettings, AdminUser, DeviceInfo, GlossaryItem, RegistrationPolicy, RetentionInfo, ReviewClient, Role, Room } from "../api";
import { DestructiveConfirm, OneTimeSecret, Section, SubNav, useErrorText } from "../components/console";

export type AdminSection = "users" | "domains" | "devices" | "glossary" | "retention";
const HREF: Record<AdminSection, string> = { users: "#/admin", domains: "#/admin/domain", devices: "#/admin/perangkat", glossary: "#/admin/glosarium", retention: "#/admin/retensi" };
const dt = (iso: string | null) => (iso ? new Date(iso).toLocaleString("id-ID", { dateStyle: "medium", timeStyle: "short" }) : "—");

/** Konsol Admin TI (design system §4.19–4.20, 4.23–4.24). Engine menegakkan peran `admin`. */
export function AdminConsole({ client, section, notify, myId }: { client: ReviewClient; section: AdminSection; notify: (m: string) => void; myId: string }) {
  const { t } = useTranslation();
  const nav: AdminSection[] = ["users", "domains", "devices", "glossary", "retention"];
  const navLabel: Record<AdminSection, string> = { users: t("admin.navUsers"), domains: t("admin.navDomains"), devices: t("admin.navDevices"), glossary: t("admin.navGlossary"), retention: t("admin.navRetention") };
  return (
    <div className="mm-stack console" style={{ gap: "var(--space-5)" }}>
      <header className="mm-stack" style={{ gap: "var(--space-2)" }}>
        <h1 className="mm-h page-title">{t("admin.title")}</h1>
        <p className="mm-muted" style={{ margin: 0 }}>{t("admin.intro")}</p>
      </header>
      <SubNav label={t("admin.title")} current={HREF[section]} items={nav.map((n) => ({ href: HREF[n], label: navLabel[n] }))} />
      {section === "users" && <UsersView client={client} notify={notify} myId={myId} />}
      {section === "domains" && <DomainsView client={client} notify={notify} />}
      {section === "devices" && <DevicesView client={client} notify={notify} />}
      {section === "glossary" && <GlossaryView client={client} notify={notify} />}
      {section === "retention" && <RetentionView client={client} />}
    </div>
  );
}

function UsersView({ client, notify, myId }: { client: ReviewClient; notify: (m: string) => void; myId: string }) {
  const { t } = useTranslation();
  const errText = useErrorText("admin.errors");
  const [q, setQ] = useState("");
  const [users, setUsers] = useState<AdminUser[] | null>(null);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const load = useCallback(async () => setUsers(await client.adminUsers(q)), [client, q]);
  useEffect(() => { void load(); }, [load]);
  const replace = (u: AdminUser) => setUsers((list) => list?.map((x) => (x.id === u.id ? u : x)) ?? null);
  const guard = async (fn: () => Promise<void>) => { try { await fn(); } catch (e) { notify(errText(e)); } };

  return (
    <div className="mm-stack" style={{ gap: "var(--space-5)" }}>
      <Section id="users-title" title={t("admin.navUsers")}>
        <label className="mm-field" style={{ maxWidth: 360 }}>
          <span className="mm-field__label">{t("admin.search")}</span>
          <input className="mm-input" type="search" value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        {users && (
          <div className="mm-table-wrap" tabIndex={0} role="region" aria-label={t("admin.navUsers")}>
            <table className="mm-table" data-testid="users-table">
              <thead><tr>{["colName", "colEmail", "colRoles", "colLogin", "colLast", "colStatus", "colAction"].map((c) => <th key={c} scope="col">{t(`admin.${c}`)}</th>)}</tr></thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id} data-id={u.id}>
                    <td>{u.displayName}</td>
                    <td>{u.email ?? "—"}</td>
                    <td>
                      <fieldset className="role-set"><legend className="sr-only">{t("admin.rolesOf", { name: u.displayName })}</legend>
                        {(["admin", "dpo"] as Role[]).map((r) => (
                          <label key={r} className="mm-row" style={{ gap: 4 }}>
                            <input type="checkbox" checked={u.roles.includes(r)} onChange={(e) => {
                              const roles = (e.target.checked ? [...u.roles, r] : u.roles.filter((x) => x !== r)).sort() as Role[];
                              replace({ ...u, roles }); // optimistis: langsung terlihat, dikembalikan bila server menolak
                              void client.adminSetRoles(u.id, roles).then((saved) => { replace(saved); notify(t("admin.saved")); },
                                (err: unknown) => { replace(u); notify(errText(err)); });
                            }} />{t(`admin.role.${r}`)}
                          </label>
                        ))}
                      </fieldset>
                    </td>
                    <td>{[u.hasPassword && t("admin.loginPassword"), u.sso && t("admin.loginSso")].filter(Boolean).join(" · ") || <span className="mm-cap">{t("admin.loginNone")}</span>}</td>
                    <td className="mm-num">{dt(u.lastLoginAt)}</td>
                    <td><span className={`mm-status ${u.active ? "mm-status--granted" : "mm-status--declined"}`}>{u.active ? t("admin.active") : t("admin.inactive")}</span></td>
                    <td>
                      <div className="mm-row" style={{ gap: 4, flexWrap: "nowrap" }}>
                        {u.id !== myId && (
                          <button type="button" className="mm-btn mm-btn--ghost btn-sm" onClick={() => void guard(async () => { replace(await client.adminPatchUser(u.id, { active: !u.active })); notify(t("admin.saved")); })}>
                            {u.active ? t("admin.deactivate") : t("admin.activate")}</button>
                        )}
                        <button type="button" className="mm-btn mm-btn--ghost btn-sm" onClick={() => void guard(async () => { const r = await client.adminRevokeSessions(u.id); notify(t("admin.revoked", { count: r.revoked })); })}>
                          {t("admin.revoke")}</button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>
      <Section id="adduser-title" title={t("admin.addUser")} intro={t("admin.addUserHint")}>
        <form className="mm-row" style={{ alignItems: "flex-end" }} onSubmit={(e) => {
          e.preventDefault();
          void guard(async () => { await client.adminCreateUser({ displayName: name, email }); setName(""); setEmail(""); notify(t("admin.saved")); await load(); });
        }}>
          <label className="mm-field"><span className="mm-field__label">{t("admin.name")}</span><input className="mm-input" value={name} onChange={(e) => setName(e.target.value)} required minLength={2} /></label>
          <label className="mm-field"><span className="mm-field__label">{t("admin.email")}</span><input className="mm-input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
          <button type="submit" className="mm-btn mm-btn--secondary" disabled={name.trim().length < 2 || !email.includes("@")}><Plus size={16} aria-hidden />{t("admin.add")}</button>
        </form>
      </Section>
    </div>
  );
}

function DomainsView({ client, notify }: { client: ReviewClient; notify: (m: string) => void }) {
  const { t } = useTranslation();
  const errText = useErrorText("admin.errors");
  const [st, setSt] = useState<AdminSettings | null>(null);
  const [domain, setDomain] = useState("");
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { void client.adminSettings().then(setSt); }, [client]);
  if (!st) return null;
  return (
    <div className="mm-stack" style={{ gap: "var(--space-5)" }}>
      <Section id="dom-title" title={t("admin.domainsTitle")} intro={t("admin.domainsHint")}>
        {st.domains.length === 0 ? <p className="mm-banner mm-banner--warn">{t("admin.noDomains")}</p> : (
          <ul className="mm-tokenlist" aria-label={t("admin.domainsTitle")}>
            {st.domains.map((d) => (
              <li key={d}>{d}<button type="button" aria-label={t("admin.domainRemove", { domain: d })} onClick={async () => {
                try { const r = await client.adminRemoveDomain(d); setSt({ ...st, domains: r.domains }); notify(t("admin.saved")); } catch (e) { notify(errText(e)); }
              }}><X size={16} aria-hidden /></button></li>
            ))}
          </ul>
        )}
        <form className="mm-row" style={{ alignItems: "flex-start" }} onSubmit={async (e) => {
          e.preventDefault();
          try { const r = await client.adminAddDomain(domain); setSt({ ...st, domains: r.domains }); setDomain(""); setErr(null); notify(t("admin.saved")); }
          catch (er) { setErr(errText(er)); }
        }}>
          <div className="mm-field" style={{ maxWidth: 320 }}>
            <label className="mm-field__label" htmlFor="dom-new">{t("admin.domainAdd")}</label>
            <input id="dom-new" className="mm-input" value={domain} onChange={(e) => setDomain(e.target.value)} placeholder="kantor.co.id" aria-invalid={err ? true : undefined} aria-describedby={err ? "dom-err" : undefined} />
            {err && <span id="dom-err" className="mm-field__error" role="alert">{err}</span>}
          </div>
          <button type="submit" className="mm-btn mm-btn--secondary" style={{ marginTop: 24 }} disabled={!domain.trim()}><Plus size={16} aria-hidden />{t("admin.add")}</button>
        </form>
      </Section>
      <Section id="pol-title" title={t("admin.policyTitle")}>
        <fieldset className="mm-stack" style={{ border: 0, padding: 0, margin: 0, gap: "var(--space-2)" }}>
          <legend className="sr-only">{t("admin.policyTitle")}</legend>
          {(["open", "directory", "off"] as RegistrationPolicy[]).map((p) => (
            <label key={p} className="mm-row radio-row">
              <input type="radio" name="policy" value={p} checked={st.registration === p} onChange={async () => {
                const prev = st.registration;
                setSt({ ...st, registration: p }); // optimistis
                try { await client.adminSetRegistration(p); notify(t("admin.saved")); } catch (e) { setSt({ ...st, registration: prev }); notify(errText(e)); }
              }} />{t(`admin.policy.${p}`)}
            </label>
          ))}
        </fieldset>
        {st.registration === "open" && st.domains.length === 0 && <p className="mm-banner mm-banner--warn">{t("admin.policyWarn")}</p>}
        <p className="mm-cap" style={{ margin: 0 }}>{st.oidc ? t("admin.ssoOn") : t("admin.ssoOff")}</p>
      </Section>
    </div>
  );
}

function DevicesView({ client, notify }: { client: ReviewClient; notify: (m: string) => void }) {
  const { t } = useTranslation();
  const errText = useErrorText("admin.errors");
  const [rooms, setRooms] = useState<Room[]>([]);
  const [devices, setDevices] = useState<DeviceInfo[] | null>(null);
  const [roomId, setRoomId] = useState("");
  const [label, setLabel] = useState("");
  const [secret, setSecret] = useState<{ label: string; token: string } | null>(null);
  const [revoke, setRevoke] = useState<DeviceInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(async () => setDevices(await client.adminDevices()), [client]);
  useEffect(() => { void client.adminRooms().then((r) => { setRooms(r); setRoomId(r[0]?.id ?? ""); }); void load(); }, [client, load]);
  return (
    <Section id="dev-title" title={t("admin.devicesTitle")}>
      <form className="mm-row" style={{ alignItems: "flex-end" }} onSubmit={async (e) => {
        e.preventDefault();
        try { const r = await client.adminPairDevice({ roomId, label }); setSecret({ label: r.device.label, token: r.token }); setLabel(""); await load(); } catch (er) { notify(errText(er)); }
      }}>
        <div className="mm-field"><label className="mm-field__label" htmlFor="dev-room">{t("admin.room")}</label>
          <select id="dev-room" className="mm-select" value={roomId} onChange={(e) => setRoomId(e.target.value)}>{rooms.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select></div>
        <label className="mm-field"><span className="mm-field__label">{t("admin.label")}</span><input className="mm-input" value={label} onChange={(e) => setLabel(e.target.value)} placeholder="Tablet Merapi 2" /></label>
        <button type="submit" className="mm-btn mm-btn--primary" disabled={!roomId || label.trim().length < 2}><Tablet size={16} aria-hidden />{t("admin.pair")}</button>
      </form>
      {devices && (
        <div className="mm-table-wrap" tabIndex={0} role="region" aria-label={t("admin.devicesTitle")}>
          <table className="mm-table" data-testid="devices-table">
            <thead><tr>{["colDevice", "colRoom", "colCreated", "colSeen", "colStatus", "colAction"].map((c) => <th key={c} scope="col">{t(`admin.${c}`)}</th>)}</tr></thead>
            <tbody>
              {devices.map((d) => (
                <tr key={d.id} data-id={d.id}>
                  <td>{d.label}</td><td>{d.roomName}</td><td className="mm-num">{dt(d.createdAt)}</td><td className="mm-num">{dt(d.lastSeenAt)}</td>
                  <td><span className={`mm-status ${d.revokedAt ? "mm-status--declined" : "mm-status--granted"}`}>{d.revokedAt ? t("admin.deviceRevoked") : t("admin.deviceActive")}</span></td>
                  <td>{!d.revokedAt && <button type="button" className="mm-btn mm-btn--ghost btn-sm" onClick={() => setRevoke(d)}>{t("admin.revokeDevice")}</button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <OneTimeSecret open={secret !== null} title={t("admin.pairedTitle", { label: secret?.label ?? "" })} secret={secret?.token ?? ""} onDone={() => setSecret(null)} />
      <DestructiveConfirm open={revoke !== null} busy={busy} title={t("admin.revokeTitle", { label: revoke?.label ?? "" })} description={t("admin.revokeDesc")}
        confirmLabel={t("admin.revokeDevice")} onCancel={() => setRevoke(null)} onConfirm={async () => {
          if (!revoke) return;
          setBusy(true);
          try { await client.adminRevokeDevice(revoke.id); notify(t("admin.saved")); setRevoke(null); await load(); } catch (e) { notify(errText(e)); } finally { setBusy(false); }
        }} />
    </Section>
  );
}

function GlossaryView({ client, notify }: { client: ReviewClient; notify: (m: string) => void }) {
  const { t } = useTranslation();
  const errText = useErrorText("admin.errors");
  const [items, setItems] = useState<GlossaryItem[] | null>(null);
  const [term, setTerm] = useState("");
  const [variants, setVariants] = useState("");
  const [lang, setLang] = useState("id");
  const load = useCallback(async () => setItems(await client.adminGlossary()), [client]);
  useEffect(() => { void load(); }, [load]);
  return (
    <Section id="glo-title" title={t("admin.glossaryTitle")}>
      <form className="mm-row" style={{ alignItems: "flex-end" }} onSubmit={async (e) => {
        e.preventDefault();
        try { await client.adminAddGlossary({ canonical: term, variants: variants.split(",").map((v) => v.trim()).filter(Boolean), lang }); setTerm(""); setVariants(""); notify(t("admin.saved")); await load(); }
        catch (er) { notify(errText(er)); }
      }}>
        <label className="mm-field"><span className="mm-field__label">{t("admin.term")}</span><input className="mm-input" value={term} onChange={(e) => setTerm(e.target.value)} placeholder="cross-dock" /></label>
        <label className="mm-field" style={{ flex: 1, minWidth: 220 }}><span className="mm-field__label">{t("admin.variants")}</span><input className="mm-input" value={variants} onChange={(e) => setVariants(e.target.value)} placeholder="kros dok, krosdok" /></label>
        <div className="mm-field"><label className="mm-field__label" htmlFor="glo-lang">{t("admin.lang")}</label>
          <select id="glo-lang" className="mm-select" value={lang} onChange={(e) => setLang(e.target.value)}>{["id", "en", "mix"].map((l) => <option key={l} value={l}>{t(`admin.langs.${l}`)}</option>)}</select></div>
        <button type="submit" className="mm-btn mm-btn--secondary" disabled={!term.trim()}><Plus size={16} aria-hidden />{t("admin.add")}</button>
      </form>
      {items && (
        <div className="mm-table-wrap" tabIndex={0} role="region" aria-label={t("admin.glossaryTitle")}>
          <table className="mm-table" data-testid="glossary-table">
            <thead><tr>{["term", "variants", "lang", "colAction"].map((c) => <th key={c} scope="col">{t(`admin.${c}`)}</th>)}</tr></thead>
            <tbody>
              {items.map((g) => (
                <tr key={g.id}><td><b>{g.canonical}</b></td><td>{g.variants.join(", ") || "—"}</td><td>{t(`admin.langs.${g.lang}`, { defaultValue: g.lang })}</td>
                  <td><button type="button" className="mm-btn mm-btn--ghost btn-sm" aria-label={t("admin.removeTerm", { term: g.canonical })} onClick={async () => {
                    try { await client.adminDeleteGlossary(g.id); notify(t("admin.saved")); await load(); } catch (e) { notify(errText(e)); }
                  }}><Trash2 size={14} aria-hidden />{t("admin.remove")}</button></td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Section>
  );
}

function RetentionView({ client }: { client: ReviewClient }) {
  const { t } = useTranslation();
  const [r, setR] = useState<RetentionInfo | null>(null);
  useEffect(() => { void client.adminRetention().then(setR); }, [client]);
  if (!r) return null;
  const rows: Array<[string, string]> = [
    [t("admin.ret.audio"), t("admin.ret.audioV", { days: r.audioDaysDefault })],
    [t("admin.ret.conf"), t("admin.ret.confV")],
    [t("admin.ret.vp"), t("admin.ret.vpV", { days: r.voiceprintIdleDays })],
    [t("admin.ret.session"), t("admin.ret.sessionV", { idle: r.sessionIdleMinutes, max: r.sessionMaxHours })],
    [t("admin.ret.dsr"), t("admin.ret.dsrV", { hours: r.dsrSlaHours })],
    [t("admin.ret.stored"), String(r.recordingsWithAudio)],
    [t("admin.ret.last"), dt(r.lastPurgeAt)],
  ];
  return (
    <Section id="ret-title" title={t("admin.retentionTitle")}>
      <p className="mm-banner mm-banner--info">{t("admin.retentionNote")}</p>
      <dl className="kv">{rows.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
    </Section>
  );
}
