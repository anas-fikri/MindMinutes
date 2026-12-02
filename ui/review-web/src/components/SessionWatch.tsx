import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, type ReviewClient } from "../api";
import { Modal } from "./common";

/** Peringatan muncul bila sisa sesi ≤ 5 menit. */
export const WARN_MS = 5 * 60_000;

type Deadline = { at: number; absolute: boolean };
const mmss = (ms: number) => { const s = Math.max(0, Math.ceil(ms / 1000)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };

/**
 * Mengawasi batas sesi cookie. Status dibaca dari engine (tanpa memperpanjang sesi) tepat sebelum jendela peringatan,
 * karena tab lain atau simpan-otomatis mungkin sudah memperpanjangnya. Mode token PoC (tanpa sesi cookie) tidak diawasi.
 */
export function SessionWatch({ client, onExpired, onLogout }: { client: ReviewClient; onExpired: () => void; onLogout: () => void }) {
  const { t } = useTranslation();
  const [deadline, setDeadline] = useState<Deadline | null>(null);
  const [warn, setWarn] = useState(false);
  const [now, setNow] = useState(Date.now());
  const [busy, setBusy] = useState(false);

  const apply = useCallback((s: { idleExpiresAt: string; absoluteExpiresAt: string }) => {
    const idle = Date.parse(s.idleExpiresAt), abs = Date.parse(s.absoluteExpiresAt);
    setDeadline({ at: Math.min(idle, abs), absolute: abs <= idle });
  }, []);
  const refresh = useCallback(async () => {
    try { apply(await client.sessionStatus()); }
    catch (e) {
      if (e instanceof ApiError && e.status === 401 && e.reason === "session_expired") onExpired();
      else setDeadline(null); // no_session (token PoC) atau engine tak terjangkau: jangan menebak
    }
  }, [client, apply, onExpired]);

  useEffect(() => { void refresh(); }, [refresh]);
  useEffect(() => {
    const onVisible = () => { if (document.visibilityState === "visible") void refresh(); }; // laptop bangun dari tidur
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [refresh]);

  // Jadwalkan cek ulang tepat sebelum jendela peringatan; di dalam jendela: tampilkan peringatan.
  useEffect(() => {
    if (!deadline) return;
    const delay = deadline.at - WARN_MS - Date.now();
    if (delay <= 0) { setNow(Date.now()); setWarn(true); return; }
    setWarn(false);
    const id = setTimeout(() => void refresh(), delay);
    return () => clearTimeout(id);
  }, [deadline, refresh]);

  // Hitung mundur; di nol, tanya engine sekali (mungkin diperpanjang di tab lain) — 401 berarti selesai.
  useEffect(() => {
    if (!warn || !deadline) return;
    const id = setInterval(() => {
      const n = Date.now();
      setNow(n);
      if (n >= deadline.at) { clearInterval(id); void refresh(); }
    }, 1000);
    return () => clearInterval(id);
  }, [warn, deadline, refresh]);

  const extend = async () => {
    setBusy(true);
    try { apply(await client.extendSession()); }
    catch (e) { if (e instanceof ApiError && e.status === 401) onExpired(); }
    finally { setBusy(false); }
  };

  if (!warn || !deadline) return null;
  const canExtend = !deadline.absolute;
  return (
    <Modal open onOpenChange={(o) => { if (!o && canExtend) void extend(); }} title={t("session.title")}
      description={canExtend ? t("session.idle") : t("session.absolute")}>
      <p className="session-timer" role="timer" aria-live="off" aria-label={t("session.left", { time: mmss(deadline.at - now) })}>{mmss(deadline.at - now)}</p>
      <p className="mm-cap" style={{ margin: 0 }}>{t("session.saved")}</p>
      <div className="mm-choices">
        <button type="button" className="mm-btn mm-btn--secondary" onClick={onLogout}>{t("session.logout")}</button>
        {canExtend && <button type="button" className="mm-btn mm-btn--primary" disabled={busy} onClick={() => void extend()} autoFocus>{t("session.stay")}</button>}
      </div>
    </Modal>
  );
}
