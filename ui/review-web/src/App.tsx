import { useCallback, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { AudioLines, LogOut } from "lucide-react";
import { ApiError, createClient, readToken, USER_TOKEN_KEY, type AuthConfig, type ReviewClient } from "./api";
import { Toast } from "./components/common";
import { PrivacyCenter } from "./screens/PrivacyCenter";
import { ReviewScreen } from "./screens/ReviewScreen";
import { LoginScreen, MeetingList, MinutesView } from "./screens/Screens";

type Route = { view: "list" } | { view: "privacy" } | { view: "review"; id: string } | { view: "minutes"; id: string };

function parseHash(): Route {
  if (location.hash === "#/privasi") return { view: "privacy" };
  const m = /^#\/(review|minutes)\/([\w-]+)$/.exec(location.hash);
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
  const [me, setMe] = useState<{ displayName: string } | null>(null);
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [needLogin, setNeedLogin] = useState(false);
  const [loginError] = useState<string | null>(takeLoginError);
  const [tokenErr, setTokenErr] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => { const f = () => setRoute(parseHash()); window.addEventListener("hashchange", f); return () => window.removeEventListener("hashchange", f); }, []);
  useEffect(() => { if (!toast) return; const id = setTimeout(() => setToast(null), 5000); return () => clearTimeout(id); }, [toast]);

  const auth = useCallback(async () => {
    try { setMe(await client.me()); setNeedLogin(false); setTokenErr(false); }
    catch (e) {
      setNeedLogin(true);
      if (e instanceof ApiError && e.status === 401 && readToken()) setTokenErr(true);
      try { setConfig(await client.authConfig()); } catch { setConfig({ oidc: false, userTokens: false }); }
    }
  }, [client]);
  useEffect(() => { void auth(); }, [auth]);

  const logout = async () => {
    let url: string | null = null;
    try { url = await client.logout(); } catch { /* sesi mungkin sudah habis */ }
    try { localStorage.removeItem(USER_TOKEN_KEY); } catch { /* */ }
    setMe(null);
    if (url) { location.assign(url); return; }
    await auth();
  };

  const go = (r: Route) => { location.hash = r.view === "list" ? "#/" : r.view === "privacy" ? "#/privasi" : `#/${r.view}/${r.id}`; };
  const section = route.view === "privacy" ? "privacy" : "meetings";

  return (
    <div className="app">
      <header className="app__bar">
        <span className="app__brand"><AudioLines size={22} aria-hidden />{t("app.name")} <span className="mm-cap">· {t("app.sub")}</span></span>
        {me && (
          <nav aria-label={t("app.nav")} className="app__nav">
            <a href="#/" aria-current={section === "meetings" ? "page" : undefined}>{t("app.navMeetings")}</a>
            <a href="#/privasi" aria-current={section === "privacy" ? "page" : undefined}>{t("app.navPrivacy")}</a>
          </nav>
        )}
        <div className="mm-row">
          {client.mode === "mock" && <span className="mm-badge mm-badge--warning">{t("app.mock")}</span>}
          {me && <span className="mm-cap">{me.displayName}</span>}
          {me && client.mode === "http" && (
            <button type="button" className="mm-btn mm-btn--ghost" onClick={() => void logout()}><LogOut size={16} aria-hidden />{t("app.logout")}</button>
          )}
        </div>
      </header>
      <main className="app__main">
        {needLogin ? (
          <LoginScreen config={config} loginError={loginError} tokenError={tokenErr}
            onToken={(tok) => { try { localStorage.setItem(USER_TOKEN_KEY, tok); } catch { /* */ } void auth(); }} />
        ) : !me ? null : route.view === "review" ? (
          <ReviewScreen client={client} meetingId={route.id} notify={setToast} onBack={() => go({ view: "list" })} onPublished={() => go({ view: "minutes", id: route.id })} />
        ) : route.view === "minutes" ? (
          <MinutesView client={client} meetingId={route.id} onBack={() => go({ view: "list" })} />
        ) : route.view === "privacy" ? (
          <PrivacyCenter client={client} notify={setToast} />
        ) : (
          <MeetingList client={client} onOpen={(id) => go({ view: "review", id })} onView={(id) => go({ view: "minutes", id })} />
        )}
      </main>
      {toast && <Toast message={toast} onClose={() => setToast(null)} />}
    </div>
  );
}
