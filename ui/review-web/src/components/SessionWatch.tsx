import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, type ReviewClient, type SessionStatus } from "../api";
import { flushPending } from "../flush";
import { Modal } from "./common";

/** Peringatan muncul bila sisa sesi ≤ 5 menit. */
export const WARN_MS = 5 * 60_000;
/** Simpanan tertunda dikirim sebelum batas habis. */
const FLUSH_MS = 10_000;
/** Engine tak terjangkau (jaringan/5xx): coba lagi, jangan berhenti mengawasi. */
const RETRY_MS = 30_000;

type Deadline = { at: number; absolute: boolean };
const mmss = (ms: number) => { const s = Math.max(0, Math.ceil(ms / 1000)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };

/**
 * Mengawasi batas sesi cookie. Status dibaca dari engine (tanpa memperpanjang sesi) tepat sebelum jendela peringatan,
 * karena tab lain atau simpan-otomatis mungkin sudah memperpanjangnya. Deadline = jam lokal + SISA DETIK dari engine,
 * jadi jam klien yang meleset tidak menggeser peringatan. Mode token PoC (tanpa sesi cookie) tidak diawasi.
 */
export function SessionWatch({ client, onExpired, onLogout }: { client: ReviewClient; onExpired: () => void; onLogout: () => void }) {
  const { t } = useTranslation();
  const [deadline, setDeadline] = useState<Deadline | null>(null);
  const [warn, setWarn] = useState(false);
  const [now, setNow] = useState(Date.now());
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(false);
  const [dismissed, setDismissed] = useState(false); // dialog batas absolut ditutup; hitung mundur & flush tetap jalan
  const retry = useRef<number | undefined>(undefined);
  const mounted = useRef(true); // respons yang tiba setelah dilepas (mis. setelah keluar) tidak boleh menjadwalkan ulang

  const apply = useCallback((s: SessionStatus) => {
    const at = Date.now() + Math.min(s.idleRemainingS, s.absoluteRemainingS) * 1000;
    setDeadline({ at, absolute: s.absoluteRemainingS <= s.idleRemainingS });
  }, []);
  const refresh = useCallback(async () => {
    clearTimeout(retry.current);
    try { const s = await client.sessionStatus(); if (mounted.current) apply(s); }
    catch (e) {
      if (!mounted.current) return;
      if (!(e instanceof ApiError) || e.status !== 401) { retry.current = window.setTimeout(() => void refresh(), RETRY_MS); return; }
      if (e.reason !== "session_expired") { setDeadline(null); return; } // no_session: mode token PoC
      // Cookie basi tapi masih masuk lewat token PoC? me() memutuskan; 401 di sana juga memicu "sesi berakhir".
      try { await client.me(); setDeadline(null); } catch { onExpired(); }
    }
  }, [client, apply, onExpired]);

  useEffect(() => {
    mounted.current = true;
    void refresh();
    return () => { mounted.current = false; clearTimeout(retry.current); };
  }, [refresh]);
  useEffect(() => {
    const onVisible = () => { if (document.visibilityState === "visible") void refresh(); }; // laptop bangun dari tidur
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [refresh]);

  // Jadwalkan cek ulang tepat sebelum jendela peringatan; di dalam jendela: tampilkan peringatan.
  useEffect(() => {
    if (!deadline) return;
    setDismissed(false);
    const delay = deadline.at - WARN_MS - Date.now();
    if (delay <= 0) { setNow(Date.now()); setWarn(true); void flushPending(); return; }
    setWarn(false);
    const id = setTimeout(() => void refresh(), delay);
    return () => clearTimeout(id);
  }, [deadline, refresh]);

  // Hitung mundur; 10 dtk sebelum habis kirim simpanan tertunda; di nol tanya engine sekali — 401 berarti selesai.
  useEffect(() => {
    if (!warn || !deadline) return;
    let flushed = false;
    const id = setInterval(() => {
      const n = Date.now();
      setNow(n);
      if (!flushed && deadline.at - n <= FLUSH_MS) { flushed = true; void flushPending(); }
      if (n >= deadline.at) { clearInterval(id); void refresh(); }
    }, 1000);
    return () => clearInterval(id);
  }, [warn, deadline, refresh]);

  const extend = async () => {
    setBusy(true); setErr(false);
    try { apply(await client.extendSession()); }
    catch (e) { if (e instanceof ApiError && e.status === 401) onExpired(); else setErr(true); }
    finally { setBusy(false); }
  };

  if (!warn || !deadline || dismissed) return null;
  const canExtend = !deadline.absolute;
  const minutes = Math.max(1, Math.ceil((deadline.at - now) / 60_000));
  return (
    <Modal open onOpenChange={(o) => { if (!o) { if (canExtend) void extend(); else setDismissed(true); } }} title={t("session.title")}
      description={t(canExtend ? "session.idle" : "session.absolute", { count: minutes })}>
      <p className="session-timer" aria-hidden>{mmss(deadline.at - now)}</p>
      <p className="mm-cap" style={{ margin: 0 }}>{t("session.saved")}</p>
      {err && <p className="mm-banner mm-banner--err" role="alert">{t("session.extendFailed")}</p>}
      <div className="mm-choices">
        <button type="button" className="mm-btn mm-btn--secondary" onClick={onLogout}>{t("session.logout")}</button>
        {canExtend
          ? <button type="button" className="mm-btn mm-btn--primary" disabled={busy} onClick={() => void extend()} autoFocus>{t("session.stay")}</button>
          : <button type="button" className="mm-btn mm-btn--primary" onClick={() => setDismissed(true)} autoFocus>{t("session.continue")}</button>}
      </div>
    </Modal>
  );
}
