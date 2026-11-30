import { useEffect, useState, type ReactNode } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import QRCode from "qrcode";
import { useTranslation } from "react-i18next";
import { Mic, QrCode, Shield, UserPlus } from "lucide-react";
import type { GuestConsentLink, Participant } from "../engine/types";
import { recordClip } from "../recorder/capture";

/** tone: privacy HANYA untuk persetujuan/biometrik (token domain terkunci, design system §8). */
function Shell({ open, onOpenChange, title, description, icon, children, tone = "neutral" }: {
  open: boolean; onOpenChange: (o: boolean) => void; title: string; description: string; icon: ReactNode; children: ReactNode;
  tone?: "neutral" | "privacy" | "danger";
}) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="mm-overlay" />
        <Dialog.Content className="mm-dialog mm-dialog--modal">
          <span className={`mm-dialog__icon${tone === "neutral" ? "" : ` mm-dialog__icon--${tone}`}`}>{icon}</span>
          <Dialog.Title asChild><h2>{title}</h2></Dialog.Title>
          <Dialog.Description asChild><p>{description}</p></Dialog.Description>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export function AddGuestDialog({ open, onOpenChange, onAdd, absentInvitees = [], onMarkPresent }: {
  open: boolean; onOpenChange: (o: boolean) => void; onAdd: (name: string) => void;
  absentInvitees?: Participant[]; onMarkPresent?: (p: Participant) => void;
}) {
  const { t } = useTranslation();
  const [name, setName] = useState("");
  return (
    <Shell open={open} onOpenChange={onOpenChange} title={t("guest.addTitle")} description={t("guest.addDesc")} icon={<UserPlus size={20} aria-hidden />}>
      {onMarkPresent && absentInvitees.length > 0 && (
        <div className="mm-stack" style={{ gap: "var(--space-2)" }}>
          <span className="mm-cap">{t("guest.invitees")}</span>
          <div className="mm-row">
            {absentInvitees.map((p) => (
              <button key={p.id} type="button" className="mm-btn mm-btn--secondary" onClick={() => { onMarkPresent(p); onOpenChange(false); }}>{p.displayName}</button>
            ))}
          </div>
        </div>
      )}
      <form className="mm-stack" onSubmit={(e) => { e.preventDefault(); onAdd(name); setName(""); onOpenChange(false); }}>
        <label className="mm-stack" style={{ gap: 4 }}>
          <span className="mm-cap">{t("guest.name")}</span>
          <input id="guest-name" className="mm-input" value={name} onChange={(e) => setName(e.target.value)} autoFocus maxLength={60} />
        </label>
        <div className="mm-choices">
          <Dialog.Close asChild><button type="button" className="mm-btn mm-btn--secondary">{t("guest.cancel")}</button></Dialog.Close>
          <button type="submit" className="mm-btn mm-btn--primary">{t("guest.add")}</button>
        </div>
      </form>
    </Shell>
  );
}

export function GuestQrDialog({ open, onOpenChange, link, guestName, onMockScan }: {
  open: boolean; onOpenChange: (o: boolean) => void; link: GuestConsentLink | null; guestName: string; onMockScan?: () => void;
}) {
  const { t } = useTranslation();
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    if (!link) { setSrc(null); return; }
    void QRCode.toDataURL(link.url, { margin: 1, width: 224, errorCorrectionLevel: "M" }).then(setSrc);
  }, [link]);
  return (
    <Shell tone="privacy" open={open} onOpenChange={onOpenChange} title={`${t("guest.qrTitle")} · ${guestName}`} description={t("guest.qrDesc")} icon={<QrCode size={20} aria-hidden />}>
      <div className="mm-row" style={{ alignItems: "flex-start", gap: "var(--space-4)" }}>
        {src ? <img src={src} width={224} height={224} alt={`QR: ${link?.url ?? ""}`} className="mm-qr-img" /> : <div className="mm-qr-img" aria-busy="true" />}
        <div className="mm-stack" style={{ flex: 1, minWidth: 0 }}>
          <span className="mm-cap" style={{ overflowWrap: "anywhere" }}>{link ? t("guest.qrLink", { url: link.url }) : "…"}</span>
          <span className="mm-cap">{t("guest.qrExpires")}</span>
          {onMockScan && <button type="button" className="mm-btn mm-btn--ghost" onClick={onMockScan}>{t("guest.mockScan")}</button>}
        </div>
      </div>
      <Dialog.Close asChild><button type="button" className="mm-btn mm-btn--secondary">{t("guest.close")}</button></Dialog.Close>
    </Shell>
  );
}

export function VerbalConsentDialog({ open, onOpenChange, candidates, retentionDays, noticeVersion, onSubmit }: {
  open: boolean; onOpenChange: (o: boolean) => void; candidates: Participant[]; retentionDays: number; noticeVersion: string;
  onSubmit: (participantIds: string[], clip: Blob) => Promise<void>;
}) {
  const { t } = useTranslation();
  const [selected, setSelected] = useState<string[]>([]);
  const [remaining, setRemaining] = useState<number | null>(null);
  const [clip, setClip] = useState<Blob | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { if (open) { setSelected(candidates.map((c) => c.id)); setClip(null); setError(null); } }, [open, candidates]);
  const record = async () => {
    setError(null);
    try { setRemaining(10_000); setClip(await recordClip(10_000, setRemaining)); }
    catch { setError(t("rec.micError")); }
    finally { setRemaining(null); }
  };
  return (
    <Shell tone="privacy" open={open} onOpenChange={onOpenChange} title={t("verbal.title")} description={t("verbal.desc")} icon={<Shield size={20} aria-hidden />}>
      <blockquote className="mm-script">{t("verbal.script", { days: retentionDays })}</blockquote>
      <fieldset className="mm-stack" style={{ border: 0, padding: 0, margin: 0 }}>
        <legend className="mm-cap">{t("verbal.who")}</legend>
        {candidates.map((c) => (
          <label key={c.id} className="mm-row">
            <input type="checkbox" checked={selected.includes(c.id)} onChange={(e) => setSelected((s) => (e.target.checked ? [...s, c.id] : s.filter((x) => x !== c.id)))} />
            {c.displayName}
          </label>
        ))}
      </fieldset>
      {error && <p role="alert" className="mm-cap" style={{ color: "var(--danger)" }}>{error}</p>}
      <div className="mm-choices">
        <button type="button" className="mm-btn mm-btn--secondary" onClick={record} disabled={remaining !== null || !selected.length}>
          <Mic size={16} aria-hidden />{remaining !== null ? t("verbal.recording", { s: Math.ceil(remaining / 1000) }) : t("verbal.record")}
        </button>
        <button type="button" className="mm-btn mm-btn--primary" disabled={!clip || !selected.length}
          onClick={async () => { if (clip) { await onSubmit(selected, clip); onOpenChange(false); } }}>
          {t("verbal.submit")}
        </button>
      </div>
      <p className="mm-cap" style={{ margin: 0 }}>{t("verbal.noticeVersion", { v: noticeVersion })}</p>
    </Shell>
  );
}

export function ConfirmDialog({ open, onOpenChange, title, description, confirmLabel, cancelLabel, onConfirm }: {
  open: boolean; onOpenChange: (o: boolean) => void; title: string; description: string; confirmLabel: string; cancelLabel: string; onConfirm: () => void;
}) {
  return (
    <Shell open={open} onOpenChange={onOpenChange} title={title} description={description} icon={<Mic size={20} aria-hidden />}>
      <div className="mm-choices">
        <Dialog.Close asChild><button type="button" className="mm-btn mm-btn--secondary">{cancelLabel}</button></Dialog.Close>
        <button type="button" className="mm-btn mm-btn--primary" onClick={() => { onOpenChange(false); onConfirm(); }}>{confirmLabel}</button>
      </div>
    </Shell>
  );
}
