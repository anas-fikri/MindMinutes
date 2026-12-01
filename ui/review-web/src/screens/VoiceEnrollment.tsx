import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { CheckCircle2, Fingerprint, Mic as MicIcon, RotateCcw, Square, TriangleAlert } from "lucide-react";
import { debounceIssue, type QualityIssue } from "../../../shared/audio/quality";
import { ApiError, type EnrollQuality, type PrivacyOverview, type ReviewClient } from "../api";
import { micErrorOf, openMic, type Mic, type MicError, type Recording } from "../voice/capture";

/** VoiceEnrollment (design system §4.10): Penjelasan → Persetujuan → Cek mikrofon → Baca 30 dtk → Hasil. */
export const MIN_S = 20;
export const MAX_S = 30;
const AMBIENT_MS = 3000;
const TOTAL = 5;
type Step = "intro" | "consent" | "mic" | "record" | "processing" | "done" | "reject";
const STEP_NO: Record<Step, number> = { intro: 1, consent: 2, mic: 3, record: 4, processing: 5, done: 5, reject: 5 };
/** Alasan yang perlu mengukur keheningan ulang (bukan hanya membaca ulang). */
const NEEDS_AMBIENT = new Set(["background_voices", "ambient_missing", "too_noisy"]);

function save(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function VoiceEnrollment({ client, onExit, notify }: { client: ReviewClient; onExit: () => void; notify: (m: string) => void }) {
  const { t } = useTranslation();
  const [step, setStep] = useState<Step>("intro");
  const [notice, setNotice] = useState("v1.2");
  const [micErr, setMicErr] = useState<MicError | null>(null);
  const [level, setLevel] = useState(-120);
  const [issue, setIssue] = useState<QualityIssue>("ok");
  const [ambient, setAmbient] = useState<Blob | null>(null);
  const [ambientLeft, setAmbientLeft] = useState<number | null>(null);
  const [ambientWarn, setAmbientWarn] = useState(false);
  const [elapsed, setElapsed] = useState<number | null>(null);
  const [reason, setReason] = useState<string | null>(null);
  const [result, setResult] = useState<{ overview: PrivacyOverview; quality: EnrollQuality } | null>(null);
  const mic = useRef<Mic | null>(null);
  const rec = useRef<Recording | null>(null);
  const discard = useRef(false);
  const history = useRef<QualityIssue[]>([]);
  const headRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => { void client.privacy().then((o) => setNotice(o.voiceprint.noticeVersion || "v1.2")); }, [client]);
  useEffect(() => { headRef.current?.focus(); }, [step]);
  const closeMic = useCallback(() => { rec.current?.stop(); mic.current?.close(); mic.current = null; }, []);
  useEffect(() => closeMic, [closeMic]); // tutup mikrofon saat keluar dari wizard
  useEffect(() => {
    if (!mic.current || (step !== "mic" && step !== "record")) return;
    const id = window.setInterval(() => {
      const m = mic.current; if (!m) return;
      setLevel(m.levelDb());
      history.current = [...history.current.slice(-5), m.report().issue];
      setIssue(debounceIssue(history.current));
    }, 250);
    return () => clearInterval(id);
  }, [step, micErr, ambient]);

  const exit = () => { discard.current = true; closeMic(); onExit(); };

  const allowMic = async () => {
    setMicErr(null);
    try { mic.current = await openMic(); setLevel(-120); setStep("mic"); }
    catch (e) { setMicErr(e instanceof DOMException && e.name === "NotSupportedError" ? "unsupported" : micErrorOf(e)); }
  };

  const measureAmbient = async () => {
    const m = mic.current; if (!m) return;
    setAmbient(null); setAmbientWarn(false); setAmbientLeft(3);
    let loudest = -120;
    const r = m.record(AMBIENT_MS, (ms) => { setAmbientLeft(Math.max(0, Math.ceil((AMBIENT_MS - ms) / 1000))); loudest = Math.max(loudest, m.levelDb()); });
    const blob = await r.done;
    setAmbientLeft(null);
    setAmbientWarn(loudest > -50); // peringatan saja; keputusan akhir di engine (VAD pada sampel hening)
    setAmbient(blob);
  };

  const startReading = () => {
    const m = mic.current; if (!m || !ambient) return;
    discard.current = false;
    setElapsed(0);
    const r = m.record(MAX_S * 1000, (ms) => setElapsed(ms));
    rec.current = r;
    void r.done.then(async (audio) => {
      rec.current = null;
      if (discard.current) return; // "Ulangi" / keluar: rekaman dibuang, tidak dikirim
      setStep("processing");
      try {
        const res = await client.enrollVoiceprint(audio, ambient, notice);
        closeMic(); setResult(res); setStep("done"); notify(t("voice.done.heading"));
      } catch (e) {
        setReason(e instanceof ApiError && e.reason ? e.reason : "default"); setStep("reject");
      }
    });
  };
  const restart = () => { discard.current = true; rec.current?.stop(); setElapsed(null); };
  const retry = () => {
    const needAmbient = reason !== null && NEEDS_AMBIENT.has(reason);
    setReason(null); setElapsed(null);
    if (needAmbient) setAmbient(null);
    setStep(mic.current ? (needAmbient ? "mic" : "record") : "mic");
  };

  const secs = elapsed === null ? 0 : Math.min(MAX_S, Math.floor(elapsed / 1000));
  const meter = (
    <div className="mm-stack" style={{ gap: 4 }}>
      <div className="vu" role="meter" aria-label={t("voice.mic.level")} aria-valuemin={-60} aria-valuemax={0} aria-valuenow={Math.max(-60, Math.round(level))}
        aria-valuetext={`${Math.round(level)} dB · ${t(`voice.coach.${issue}`)}`}>
        <i style={{ width: `${Math.max(0, Math.min(100, ((level + 60) / 60) * 100))}%` }} data-issue={issue} />
      </div>
      <span className={`mm-cap coach coach--${issue}`} aria-live="polite">{issue === "ok" ? "" : t(`voice.coach.${issue}`)}</span>
    </div>
  );
  const notNow = step !== "processing" && step !== "done" && (
    <button type="button" className="mm-btn mm-btn--ghost" onClick={exit}>{t("voice.notNow")}</button>
  );

  return (
    <section className="panel mm-stack privacy-card voice" style={{ maxWidth: 760, margin: "0 auto", gap: "var(--space-4)" }} aria-labelledby="voice-h">
      <div className="mm-row" style={{ justifyContent: "space-between" }}>
        <span className="mm-cap"><Fingerprint size={16} aria-hidden /> {t("voice.title")} · {t("voice.step", { n: STEP_NO[step], total: TOTAL })}</span>
      </div>
      <div className="mm-progress" role="progressbar" aria-label={t("voice.title")} aria-valuemin={1} aria-valuemax={TOTAL} aria-valuenow={STEP_NO[step]}>
        <i style={{ width: `${(STEP_NO[step] / TOTAL) * 100}%` }} />
      </div>

      {step === "intro" && (<>
        <h1 id="voice-h" ref={headRef} tabIndex={-1} className="mm-h page-title">{t("voice.intro.heading")}</h1>
        <p style={{ margin: 0 }}>{t("voice.intro.lead")}</p>
        <ul className="voice-points">{(t("voice.intro.points", { returnObjects: true }) as string[]).map((p) => <li key={p}>{p}</li>)}</ul>
        <p className="mm-cap" style={{ margin: 0 }}>{t("voice.intro.need")}</p>
        <div className="mm-row"><button type="button" className="mm-btn mm-btn--primary" onClick={() => setStep("consent")}>{t("voice.next")}</button>{notNow}</div>
      </>)}

      {step === "consent" && (<>
        <h1 id="voice-h" ref={headRef} tabIndex={-1} className="mm-h page-title">{t("voice.consent.heading")}</h1>
        <p style={{ margin: 0 }}>{t("voice.consent.lead")}</p>
        <dl className="kv consent-kv">
          {Object.entries(t("voice.consent.rows", { returnObjects: true }) as Record<string, [string, string]>).map(([k, [label, value]]) => (
            <div key={k}><dt>{label}</dt><dd>{value}</dd></div>
          ))}
        </dl>
        <p className="mm-cap" style={{ margin: 0 }}>{t("voice.consent.version", { v: notice })}</p>
        {/* Equal-weight choice (design system §5): setuju dan menolak berbobot visual sama */}
        <div className="mm-choices voice-choices">
          <button type="button" className="mm-btn mm-btn--secondary" onClick={exit}>{t("voice.notNow")}</button>
          <button type="button" className="mm-btn mm-btn--secondary" onClick={() => void allowMic().then(() => undefined)}>{t("voice.consent.agree")}</button>
        </div>
        {micErr && <p className="mm-banner mm-banner--err" role="alert">{t(`voice.mic.errors.${micErr}`)}</p>}
      </>)}

      {step === "mic" && (<>
        <h1 id="voice-h" ref={headRef} tabIndex={-1} className="mm-h page-title">{t("voice.mic.heading")}</h1>
        <p style={{ margin: 0 }}>{t("voice.mic.lead")}</p>
        {meter}
        {ambientLeft !== null
          ? <p className="mm-banner mm-banner--info" role="status"><MicIcon size={18} aria-hidden />{t("voice.mic.measuring", { s: ambientLeft })}</p>
          : ambient && (ambientWarn
            ? <p className="mm-banner mm-banner--warn" role="status"><TriangleAlert size={18} aria-hidden />{t("voice.mic.quietWarn")}</p>
            : <p className="mm-banner mm-banner--ok" role="status"><CheckCircle2 size={18} aria-hidden />{t("voice.mic.quietOk")}</p>)}
        <div className="mm-row">
          <button type="button" className={`mm-btn ${ambient ? "mm-btn--secondary" : "mm-btn--primary"}`} disabled={ambientLeft !== null} onClick={() => void measureAmbient()}>
            {ambient ? t("voice.mic.remeasure") : t("voice.mic.measure")}</button>
          {ambient && <button type="button" className="mm-btn mm-btn--primary" onClick={() => setStep("record")}>{t("voice.next")}</button>}
          {notNow}
        </div>
      </>)}

      {step === "record" && (<>
        <h1 id="voice-h" ref={headRef} tabIndex={-1} className="mm-h page-title">{t("voice.record.heading")}</h1>
        <p className="mm-cap" style={{ margin: 0 }}>{t("voice.record.lead")}</p>
        <blockquote className="reading" lang="id">{t("voice.record.text")}</blockquote>
        {meter}
        <p className="mm-num timer" aria-live="off" data-testid="voice-timer">{t("voice.record.elapsed", { s: secs, max: MAX_S })}</p>
        <div className="mm-row">
          {elapsed === null
            ? <button type="button" className="mm-btn mm-btn--primary" onClick={startReading}><MicIcon size={16} aria-hidden />{t("voice.record.start")}</button>
            : (<>
              <button type="button" className="mm-btn mm-btn--primary" disabled={secs < MIN_S} onClick={() => rec.current?.stop()}><Square size={16} aria-hidden />{t("voice.record.finish")}</button>
              <button type="button" className="mm-btn mm-btn--secondary" onClick={restart}><RotateCcw size={16} aria-hidden />{t("voice.record.restart")}</button>
            </>)}
          {notNow}
        </div>
        {elapsed !== null && secs < MIN_S && <p className="mm-cap" style={{ margin: 0 }}>{t("voice.record.minHint", { min: MIN_S })}</p>}
      </>)}

      {step === "processing" && (<>
        <h1 id="voice-h" ref={headRef} tabIndex={-1} className="mm-h page-title">{t("voice.record.heading")}</h1>
        <p className="mm-banner mm-banner--info" role="status" aria-busy="true">{t("voice.processing")}</p>
      </>)}

      {step === "reject" && (<>
        <h1 id="voice-h" ref={headRef} tabIndex={-1} className="mm-h page-title">{t("voice.reject.heading")}</h1>
        <p className="mm-banner mm-banner--warn" role="alert" data-reason={reason ?? ""}>
          <TriangleAlert size={18} aria-hidden />{t(`voice.reject.reasons.${reason}`, { defaultValue: t("voice.reject.reasons.default") })}</p>
        <div className="mm-row">
          {reason !== "too_many_attempts" && reason !== "voiceprint_unavailable" && reason !== "notice_outdated" &&
            <button type="button" className="mm-btn mm-btn--primary" onClick={retry}><RotateCcw size={16} aria-hidden />{t("voice.reject.retry")}</button>}
          {notNow}
        </div>
      </>)}

      {step === "done" && result && (<>
        <h1 id="voice-h" ref={headRef} tabIndex={-1} className="mm-h page-title"><CheckCircle2 size={24} aria-hidden className="ok-icon" /> {t("voice.done.heading")}</h1>
        <p style={{ margin: 0 }}>{t("voice.done.lead")}</p>
        {typeof result.quality.speech_s === "number" && <p className="mm-cap" style={{ margin: 0 }}>{t("voice.done.speech", { s: Math.round(result.quality.speech_s) })}</p>}
        <div className="mm-row">
          <button type="button" className="mm-btn mm-btn--primary" onClick={onExit}>{t("voice.done.back")}</button>
          {(() => {
            const c = result.overview.consents.find((x) => x.purpose === "voiceprint" && x.scope === "standing" && x.granted && !x.withdrawnAt);
            return c && <button type="button" className="mm-btn mm-btn--secondary" onClick={async () => save(await client.consentReceipt(c.id), `tanda-terima-${c.id}.json`)}>{t("voice.done.receipt")}</button>;
          })()}
        </div>
      </>)}
    </section>
  );
}
