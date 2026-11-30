import { useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { AlertOctagon, Check, Clock, Copy, KeyRound, TriangleAlert } from "lucide-react";
import { ApiError, type SlaState } from "../api";
import { Modal } from "./common";

/** SLA dari tenggat (design system §4.21). Logika murni, dipakai juga oleh tes unit. */
export function slaInfo(dueAt: string, status: string, resolvedAt: string | null, now = Date.now()): { state: SlaState; hours: number; date: string | null } {
  if (status === "done" || status === "rejected") return { state: "done", hours: 0, date: resolvedAt };
  const ms = new Date(dueAt).getTime() - now;
  const hours = Math.max(0, Math.round(Math.abs(ms) / 3600_000));
  return { state: ms < 0 ? "overdue" : ms <= 24 * 3600_000 ? "soon" : "ok", hours, date: null };
}

export function SlaBadge({ dueAt, status, resolvedAt }: { dueAt: string; status: string; resolvedAt: string | null }) {
  const { t } = useTranslation();
  const s = slaInfo(dueAt, status, resolvedAt);
  const Icon = s.state === "overdue" ? AlertOctagon : s.state === "done" ? Check : Clock;
  const date = s.date ? new Date(s.date).toLocaleDateString("id-ID", { day: "numeric", month: "short" }) : "";
  return <span className={`mm-sla mm-sla--${s.state}`}><Icon size={14} aria-hidden />{t(`console.sla.${s.state}`, { hours: s.hours, date })}</span>;
}

/** Aksi permanen: ketik kata kunci (default HAPUS) sebelum tombol aktif (design system §4.24). */
export function DestructiveConfirm({ open, title, description, confirmLabel, keyword = "HAPUS", busy, onConfirm, onCancel }: {
  open: boolean; title: string; description: string; confirmLabel: string; keyword?: string; busy?: boolean; onConfirm: () => void; onCancel: () => void;
}) {
  const { t } = useTranslation();
  const [typed, setTyped] = useState("");
  useEffect(() => { if (!open) setTyped(""); }, [open]);
  const ok = typed.replace(/\s+/g, "").toUpperCase() === keyword.toUpperCase();
  return (
    <Modal tone="danger" open={open} onOpenChange={(v) => { if (!v) onCancel(); }} title={title} description={description} icon={<TriangleAlert size={20} aria-hidden />}>
      <form className="mm-stack" onSubmit={(e) => { e.preventDefault(); if (ok && !busy) onConfirm(); }}>
        <label className="mm-field">
          <span className="mm-field__label">{t("console.typeToConfirm", { word: keyword })}</span>
          <input className="mm-input" value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" autoFocus />
        </label>
        <div className="mm-choices">
          <button type="button" className="mm-btn mm-btn--secondary" onClick={onCancel}>{t("console.cancel")}</button>
          <button type="submit" className="mm-btn mm-btn--danger" disabled={!ok || busy}>{confirmLabel}</button>
        </div>
      </form>
    </Modal>
  );
}

/** Rahasia yang hanya ditampilkan sekali (design system §4.23). */
export function OneTimeSecret({ open, title, secret, onDone }: { open: boolean; title: string; secret: string; onDone: () => void }) {
  const { t } = useTranslation();
  const [copied, setCopied] = useState(false);
  const codeRef = useRef<HTMLElement>(null);
  const copy = async () => {
    try { await navigator.clipboard.writeText(secret); setCopied(true); }
    catch { // izin clipboard ditolak: pilih teks agar bisa disalin manual
      const r = document.createRange(); if (codeRef.current) { r.selectNodeContents(codeRef.current); getSelection()?.removeAllRanges(); getSelection()?.addRange(r); }
    }
  };
  return (
    <Modal open={open} onOpenChange={() => undefined} title={title} description={t("console.secretWarn")} icon={<KeyRound size={20} aria-hidden />}>
      <div className="mm-secret" data-testid="one-time-secret">
        <code ref={codeRef}>{secret}</code>
        <button type="button" className="mm-btn mm-btn--secondary" onClick={() => void copy()}><Copy size={16} aria-hidden />{copied ? t("console.copied") : t("console.copy")}</button>
      </div>
      <div className="mm-choices"><button type="button" className="mm-btn mm-btn--primary" onClick={onDone}>{t("console.secretDone")}</button></div>
    </Modal>
  );
}

/** Sub-navigasi berbasis tautan: tiap bagian punya URL sendiri (design system §4.20). */
export function SubNav({ label, items, current }: { label: string; items: Array<{ href: string; label: string }>; current: string }) {
  return (
    <nav aria-label={label}>
      <div className="mm-subnav">
        {items.map((i) => <a key={i.href} href={i.href} aria-current={i.href === current ? "page" : undefined}>{i.label}</a>)}
      </div>
    </nav>
  );
}

/** Panel "tidak punya akses" (engine tetap menolak; ini hanya penjelasan). */
export function NoAccess({ role }: { role: string }) {
  const { t } = useTranslation();
  return <p className="mm-banner mm-banner--warn" role="alert">{t("console.noAccess", { role })}</p>;
}

/** Pesan galat aman dari ApiError: kode `reason` → teks i18n, fallback ke pesan umum. */
export function useErrorText(prefix: string) {
  const { t } = useTranslation();
  return (e: unknown, vars: Record<string, unknown> = {}) => {
    const reason = e instanceof ApiError ? e.reason : undefined;
    return reason ? t(`${prefix}.${reason}`, { ...vars, defaultValue: t("auth.errors.default") }) : t("auth.errors.default");
  };
}

export function Section({ title, intro, children, id }: { title: string; intro?: string; children: ReactNode; id: string }) {
  return (
    <section className="panel mm-stack" aria-labelledby={id}>
      <h2 id={id} className="mm-h">{title}</h2>
      {intro && <p className="mm-cap" style={{ margin: 0 }}>{intro}</p>}
      {children}
    </section>
  );
}
