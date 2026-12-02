import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import type { AuthConfig, ReviewClient } from "../api";
import { useErrorText } from "../components/console";

type Mode = "login" | "register" | "reset";

/** EmailAuthForm (design system §4.18): masuk/daftar dengan email kantor; SSO opsi sekunder; token dev hanya bila diizinkan engine. */
export function AuthScreen({ client, config, loginError, tokenError, onAuthed, onToken }: {
  client: ReviewClient; config: AuthConfig | null; loginError: string | null; tokenError: boolean;
  onAuthed: () => void; onToken: (t: string) => void;
}) {
  const { t } = useTranslation();
  const errText = useErrorText("auth.errors");
  const [mode, setMode] = useState<Mode>("login");
  const [step, setStep] = useState<1 | 2>(1);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(loginError ? t(`login.errors.${loginError}`, { defaultValue: t("login.errors.default") }) : null);
  const [info, setInfo] = useState<string | null>(null);
  const [token, setToken] = useState("");
  const headRef = useRef<HTMLHeadingElement>(null);
  const domains = (config?.domains ?? []).map((d) => `@${d}`).join(", ");
  const registration = config?.registration ?? "off";
  const passwordOn = config?.password !== false;

  useEffect(() => { headRef.current?.focus(); }, [mode, step]);
  const go = (m: Mode) => { setMode(m); setStep(1); setError(null); setInfo(null); setCode(""); setPassword(""); };
  const run = async (fn: () => Promise<void>) => {
    setBusy(true); setError(null);
    try { await fn(); } catch (e) { setError(errText(e, { domains })); } finally { setBusy(false); }
  };
  const onTabKey = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); go(mode === "login" ? "register" : "login"); }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (mode === "login") return void run(async () => { await client.loginPassword(email, password); onAuthed(); });
    if (step === 1) {
      return void run(async () => {
        const r = mode === "register" ? await client.registerStart(email) : await client.forgotPassword(email);
        setInfo(r.message); setStep(2);
      });
    }
    if (mode === "register") return void run(async () => { await client.registerComplete({ email, code, displayName: name, password }); onAuthed(); });
    return void run(async () => {
      await client.resetPassword({ email, code, password });
      go("login"); setInfo(t("auth.resetDone"));
    });
  };

  const heading = mode === "login" ? t("auth.title") : mode === "register" ? (step === 1 ? t("auth.registerStep1") : t("auth.registerStep2"))
    : step === 1 ? t("auth.resetTitle") : t("auth.resetStep2");
  const pwField = (label: string, autocomplete: string) => (
    <div className="mm-field">
      <label className="mm-field__label" htmlFor="pw">{label}</label>
      <div className="mm-row" style={{ flexWrap: "nowrap" }}>
        <input id="pw" className="mm-input" type={show ? "text" : "password"} autoComplete={autocomplete} value={password} required
          onChange={(e) => setPassword(e.target.value)} aria-describedby={mode !== "login" ? "pw-hint" : undefined} />
        <button type="button" className="mm-btn mm-btn--ghost" aria-pressed={show} onClick={() => setShow((v) => !v)}>{show ? t("auth.hide") : t("auth.show")}</button>
      </div>
      {mode !== "login" && <span id="pw-hint" className="mm-field__hint">{t("auth.passwordHint")}</span>}
    </div>
  );

  return (
    <div className="auth">
    <section className="mm-auth" aria-labelledby="auth-title">
      <h1 id="auth-title" ref={headRef} tabIndex={-1} className="page-title">{heading}</h1>
      {passwordOn && mode !== "reset" && step === 1 && (
        <div className="mm-segmented" role="tablist" aria-label={t("auth.tabs")} onKeyDown={onTabKey}>
          <button type="button" role="tab" aria-selected={mode === "login"} tabIndex={mode === "login" ? 0 : -1} onClick={() => go("login")}>{t("auth.tabLogin")}</button>
          {registration !== "off" && (
            <button type="button" role="tab" aria-selected={mode === "register"} tabIndex={mode === "register" ? 0 : -1} onClick={() => go("register")}>{t("auth.tabRegister")}</button>
          )}
        </div>
      )}
      {info && <p className="mm-banner mm-banner--info" role="status">{info}</p>}
      {error && <p className="mm-banner mm-banner--err" role="alert">{error}</p>}
      {mode === "register" && step === 1 && registration === "directory" && <p className="mm-cap" style={{ margin: 0 }}>{t("auth.directoryOnly")}</p>}

      {passwordOn && (
        <form className="mm-stack" onSubmit={submit} noValidate>
          {(step === 1 || mode === "login") ? (
            <div className="mm-field">
              <label className="mm-field__label" htmlFor="email">{t("auth.email")}</label>
              <input id="email" className="mm-input" type="email" autoComplete="username" inputMode="email" value={email} required
                onChange={(e) => setEmail(e.target.value)} aria-describedby={domains && mode !== "login" ? "email-hint" : undefined} />
              {domains && mode !== "login" && <span id="email-hint" className="mm-field__hint">{t("auth.emailHint", { domains })}</span>}
            </div>
          ) : (
            <p className="mm-row mm-cap" style={{ margin: 0 }}><span>{t("auth.emailUsed", { email })}</span><button type="button" className="linkish" onClick={() => setStep(1)}>{t("auth.changeEmail")}</button></p>
          )}
          {mode === "login" && pwField(t("auth.password"), "current-password")}
          {mode !== "login" && step === 2 && (<>
            <div className="mm-field">
              <label className="mm-field__label" htmlFor="code">{t("auth.code")}</label>
              {/* Tanpa maxLength: tempelan "123 456" dibersihkan dulu, baru dipotong 6 digit */}
              <input id="code" className="mm-input mm-otp" inputMode="numeric" autoComplete="one-time-code" value={code}
                onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))} aria-describedby="code-hint" required />
              <span id="code-hint" className="mm-field__hint">{t("auth.codeHint")}</span>
            </div>
            {mode === "register" && (
              <div className="mm-field">
                <label className="mm-field__label" htmlFor="name">{t("auth.name")}</label>
                <input id="name" className="mm-input" autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} required />
              </div>
            )}
            {pwField(mode === "register" ? t("auth.password") : t("auth.newPassword"), "new-password")}
          </>)}
          <button type="submit" className="mm-btn mm-btn--primary" disabled={busy} aria-busy={busy}>
            {mode === "login" ? (busy ? t("auth.loggingIn") : t("auth.login"))
              : step === 1 ? (busy ? t("auth.sending") : t("auth.sendCode"))
                : mode === "register" ? (busy ? t("auth.creating") : t("auth.createAccount")) : t("auth.saveNew")}
          </button>
          {mode === "login"
            ? <button type="button" className="linkish" style={{ alignSelf: "flex-start" }} onClick={() => go("reset")}>{t("auth.forgot")}</button>
            : mode === "reset" && <button type="button" className="linkish" style={{ alignSelf: "flex-start" }} onClick={() => go("login")}>{t("auth.back")}</button>}
        </form>
      )}

      {config?.oidc && (<>
        {passwordOn && <div className="mm-divider">{t("auth.or")}</div>}
        <button type="button" className="mm-btn mm-btn--secondary" onClick={() => location.assign(`/auth/login?return_to=${encodeURIComponent(`/${location.hash || "#/"}`)}`)}>
          {t("auth.sso")}</button>
      </>)}

      {config?.userTokens && (
        <form className="mm-stack" onSubmit={(e) => { e.preventDefault(); onToken(token.trim()); }} aria-labelledby="dev-title">
          <h2 id="dev-title" className="sec-title">{t("login.devTitle")}</h2>
          <p className="mm-cap" style={{ margin: 0 }}>{t("login.desc_dev")}</p>
          <label className="mm-field"><span className="mm-field__label">{t("login.token")}</span>
            <input className="mm-input" type="password" autoComplete="off" value={token} onChange={(e) => setToken(e.target.value)} /></label>
          {tokenError && <p role="alert" className="mm-banner mm-banner--err">{t("login.invalid")}</p>}
          <button type="submit" className="mm-btn mm-btn--secondary" disabled={!token.trim()}>{t("login.submit")}</button>
        </form>
      )}
      {config && !passwordOn && !config.oidc && !config.userTokens && <p className="mm-banner mm-banner--err">{t("login.none")}</p>}
    </section>
    <aside className="auth__about" aria-labelledby="about-title">
      <h2 id="about-title">{t("auth.about.title")}</h2>
      <ul>{(["local", "voiceprint", "review", "retention"] as const).map((k) => <li key={k}>{t(`auth.about.${k}`)}</li>)}</ul>
    </aside>
    </div>
  );
}
