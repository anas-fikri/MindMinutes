import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, createClient, readToken, SESSION_EXPIRED_EVENT, USER_TOKEN_KEY, type AuthConfig, type Me, type ReviewClient } from "./api";
import { Toast } from "./components/common";
import { NoAccess } from "./components/console";
import { SessionWatch } from "./components/SessionWatch";
import { flushPending } from "./flush";
import { AdminConsole, type AdminSection } from "./screens/AdminConsole";
import { AuthScreen } from "./screens/AuthScreen";
import { DpoConsole } from "./screens/DpoConsole";
import { PrivacyCenter } from "./screens/PrivacyCenter";
import { ReviewScreen } from "./screens/ReviewScreen";
import { VoiceEnrollment } from "./screens/VoiceEnrollment";
import { MeetingList, MinutesView } from "./screens/Screens";

type Route = { view: "list" } | { view: "privacy" } | { view: "voice" } | { view: "review"; id: string } | { view: "minutes"; id: string }
  | { view: "dpo"; section: "requests" | "audit" } | { view: "admin"; section: AdminSection };

const ADMIN_PATHS: Record<string, AdminSection> = { "": "users", domain: "domains", perangkat: "devices", glosarium: "glossary", retensi: "retention" };

function parseHash(): Route {
  const h = location.hash;
  if (h === "#/privasi") return { view: "privacy" };
  if (h === "#/privasi/sidik-suara") return { view: "voice" };
  if (h === "#/dpo") return { view: "dpo", section: "requests" };
  if (h === "#/dpo/audit") return { view: "dpo", section: "audit" };
  const a = /^#\/admin(?:\/([a-z]+))?$/.exec(h);
  if (a && (a[1] ?? "") in ADMIN_PATHS) return { view: "admin", section: ADMIN_PATHS[a[1] ?? ""]! };
  const m = /^#\/(review|minutes)\/([\w-]+)$/.exec(h);
  return m ? { view: m[1] as "review" | "minutes", id: m[2]! } : { view: "list" };
}

/** Kode galat login dari engine (?login_error=…) dibaca sekali lalu dihapus dari URL. */
function takeLoginError(): string | null {
  const q = new URLSearchParams(location.search);
  const code = q.get("login_error");
  if (code) history.replaceState(null, "", location.pathname + location.hash);
  return code && /^[a-z_]{1,40}$/.test(code) ? code : null;
}

export default function App({ client: injected }: { client?: ReviewClient }) {
  const { t } = useTranslation();
  const client = useMemo(() => injected ?? createClient(), [injected]);
  const [route, setRoute] = useState<Route>(parseHash);
  const [me, setMe] = useState<Me | null>(null);
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [needLogin, setNeedLogin] = useState(false);
  const [loginError] = useState<string | null>(takeLoginError);
  const [tokenErr, setTokenErr] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [expired, setExpired] = useState(false);
  const meRef = useRef<Me | null>(null);
  meRef.current = me;

  useEffect(() => { const f = () => setRoute(parseHash()); window.addEventListener("hashchange", f); return () => window.removeEventListener("hashchange", f); }, []);
  useEffect(() => { if (!toast) return; const id = setTimeout(() => setToast(null), 5000); return () => clearTimeout(id); }, [toast]);

  const auth = useCallback(async () => {
    try { setMe(await client.me()); setNeedLogin(false); setTokenErr(false); setExpired(false); }
    catch (e) {
      setNeedLogin(true);
      if (e instanceof ApiError && e.status === 401 && readToken()) setTokenErr(true);
      try { setConfig(await client.authConfig()); } catch { setConfig({ oidc: false, userTokens: false }); }
    }
  }, [client]);
  useEffect(() => { void auth(); }, [auth]);

  // Sesi habis/dicabut di tengah pemakaian: kembali ke layar masuk; hash halaman tetap, jadi setelah masuk kembali ke tempat yang sama.
  const expire = useCallback(() => {
    if (!meRef.current) return; // 401 saat belum masuk bukan "sesi berakhir"
    meRef.current = null; // idempoten: beberapa 401 sekaligus hanya memicu satu kali
    setMe(null); setExpired(true); void auth();
  }, [auth]);
  useEffect(() => { window.addEventListener(SESSION_EXPIRED_EVENT, expire); return () => window.removeEventListener(SESSION_EXPIRED_EVENT, expire); }, [expire]);

  const logout = async () => {
    let url: string | null = null;
    meRef.current = null; // keluar disengaja: 401 dari flush di bawah bukan "sesi berakhir"
    if (await flushPending()) setToast(t("session.unsaved")); // ketikan dalam jeda simpan otomatis dikirim sebelum sesi dicabut
    try { url = await client.logout(); } catch { /* sesi mungkin sudah habis */ }
    try { localStorage.removeItem(USER_TOKEN_KEY); } catch { /* */ }
    setMe(null);
    if (url) { location.assign(url); return; }
    await auth();
  };

  const go = (r: Route) => {
    location.hash = r.view === "list" ? "#/" : r.view === "privacy" ? "#/privasi" : r.view === "review" || r.view === "minutes" ? `#/${r.view}/${r.id}` : "#/";
  };
  const section = route.view === "privacy" || route.view === "voice" ? "privacy" : route.view === "dpo" ? "dpo" : route.view === "admin" ? "admin" : "meetings";
  const roles = me?.roles ?? [];

  return (
    <div className="app">
      <header className="app__bar">
        <span className="app__brand">{t("app.name")}</span>
        {me && (
          <nav aria-label={t("app.nav")} className="app__nav">
            <a href="#/" aria-current={section === "meetings" ? "page" : undefined}>{t("app.navMeetings")}</a>
            <a href="#/privasi" aria-current={section === "privacy" ? "page" : undefined}>{t("app.navPrivacy")}</a>
            {roles.includes("dpo") && <a href="#/dpo" aria-current={section === "dpo" ? "page" : undefined}>{t("app.navDpo")}</a>}
            {roles.includes("admin") && <a href="#/admin" aria-current={section === "admin" ? "page" : undefined}>{t("app.navAdmin")}</a>}
          </nav>
        )}
        <div className="mm-row app__user">
          {client.mode === "mock" && <span className="mm-badge mm-badge--warning">{t("app.mock")}</span>}
          {me && <span className="mm-cap">{me.displayName}</span>}
          {me && <button type="button" className="mm-btn mm-btn--ghost btn-sm" onClick={() => void logout()}>{t("app.logout")}</button>}
        </div>
      </header>
      <main className="app__main">
        {needLogin ? (
          <AuthScreen client={client} config={config} loginError={expired ? "session_expired" : loginError} tokenError={tokenErr} onAuthed={() => void auth()}
            onToken={(tok) => { try { localStorage.setItem(USER_TOKEN_KEY, tok); } catch { /* */ } void auth(); }} />
        ) : !me ? null : route.view === "dpo" ? (
          roles.includes("dpo") ? <DpoConsole client={client} section={route.section} notify={setToast} /> : <NoAccess role="DPO" />
        ) : route.view === "admin" ? (
          roles.includes("admin") ? <AdminConsole client={client} section={route.section} notify={setToast} myId={me.personId} /> : <NoAccess role="Admin" />
        ) : route.view === "review" ? (
          <ReviewScreen key={route.id} client={client} meetingId={route.id} notify={setToast} onBack={() => go({ view: "list" })} onPublished={() => go({ view: "minutes", id: route.id })} />
        ) : route.view === "minutes" ? (
          <MinutesView key={route.id} client={client} meetingId={route.id} onBack={() => go({ view: "list" })} onReopened={() => go({ view: "review", id: route.id })} />
        ) : route.view === "voice" ? (
          <VoiceEnrollment client={client} notify={setToast} onExit={() => { location.hash = "#/privasi"; }} />
        ) : route.view === "privacy" ? (
          <PrivacyCenter client={client} notify={setToast} />
        ) : (
          <MeetingList client={client} onOpen={(id) => go({ view: "review", id })} onView={(id) => go({ view: "minutes", id })} />
        )}
      </main>
      {me && <SessionWatch key={me.personId} client={client} onExpired={expire} onLogout={() => void logout()} />}
      {toast && <Toast message={toast} onClose={() => setToast(null)} />}
    </div>
  );
}
