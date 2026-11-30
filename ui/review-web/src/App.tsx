import { useCallback, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { AudioLines, LogOut } from "lucide-react";
import { ApiError, createClient, readToken, USER_TOKEN_KEY, type ReviewClient } from "./api";
import { Toast } from "./components/common";
import { ReviewScreen } from "./screens/ReviewScreen";
import { LoginScreen, MeetingList, MinutesView } from "./screens/Screens";

type Route = { view: "list" } | { view: "review"; id: string } | { view: "minutes"; id: string };

function parseHash(): Route {
  const m = /^#\/(review|minutes)\/([\w-]+)$/.exec(location.hash);
  return m ? { view: m[1] as "review" | "minutes", id: m[2]! } : { view: "list" };
}

export default function App({ client: injected }: { client?: ReviewClient }) {
  const { t } = useTranslation();
  const client = useMemo(() => injected ?? createClient(), [injected]);
  const [route, setRoute] = useState<Route>(parseHash);
  const [me, setMe] = useState<{ displayName: string } | null>(null);
  const [needLogin, setNeedLogin] = useState(false);
  const [loginErr, setLoginErr] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => { const f = () => setRoute(parseHash()); window.addEventListener("hashchange", f); return () => window.removeEventListener("hashchange", f); }, []);
  useEffect(() => { if (!toast) return; const id = setTimeout(() => setToast(null), 5000); return () => clearTimeout(id); }, [toast]);

  const auth = useCallback(async () => {
    try { setMe(await client.me()); setNeedLogin(false); setLoginErr(false); }
    catch (e) { setNeedLogin(true); if (e instanceof ApiError && e.status === 401 && readToken()) setLoginErr(true); }
  }, [client]);
  useEffect(() => { void auth(); }, [auth]);

  const go = (r: Route) => { location.hash = r.view === "list" ? "#/" : `#/${r.view}/${r.id}`; };

  return (
    <div className="app">
      <header className="app__bar">
        <span className="app__brand"><AudioLines size={22} aria-hidden />{t("app.name")} <span className="mm-cap">· {t("app.sub")}</span></span>
        <div className="mm-row">
          {client.mode === "mock" && <span className="mm-badge mm-badge--warning">{t("app.mock")}</span>}
          {me && <span className="mm-cap">{me.displayName}</span>}
          {me && client.mode === "http" && (
            <button type="button" className="mm-btn mm-btn--ghost" onClick={() => { try { localStorage.removeItem(USER_TOKEN_KEY); } catch { /* */ } setMe(null); setNeedLogin(true); }}>
              <LogOut size={16} aria-hidden />{t("app.logout")}
            </button>
          )}
        </div>
      </header>
      <main className="app__main">
        {needLogin ? (
          <LoginScreen error={loginErr} onToken={(tok) => { try { localStorage.setItem(USER_TOKEN_KEY, tok); } catch { /* */ } void auth(); }} />
        ) : !me ? null : route.view === "review" ? (
          <ReviewScreen client={client} meetingId={route.id} notify={setToast} onBack={() => go({ view: "list" })} onPublished={() => go({ view: "minutes", id: route.id })} />
        ) : route.view === "minutes" ? (
          <MinutesView client={client} meetingId={route.id} onBack={() => go({ view: "list" })} />
        ) : (
          <MeetingList client={client} onOpen={(id) => go({ view: "review", id })} onView={(id) => go({ view: "minutes", id })} />
        )}
      </main>
      {toast && <Toast message={toast} onClose={() => setToast(null)} />}
    </div>
  );
}
