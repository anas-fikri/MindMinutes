import { Children, Fragment, useState, type ReactNode } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { useTranslation } from "react-i18next";
import { AtSign, AudioLines, CircleHelp, UserCheck } from "lucide-react";
import type { IdentitySource, ReviewParticipant } from "../api/types";

const SPK = ["spk-0", "spk-2", "spk-3", "spk-5", "spk-7", "spk-9", "spk-1", "spk-4", "spk-6", "spk-8", "spk-10", "spk-11"];
export const speakerColor = (clusterId: string) => `var(--${SPK[(Number(clusterId.replace(/\D/g, "")) || 0) % SPK.length]})`;

const ICONS = { voiceprint: AudioLines, manual: UserCheck, name_mention: AtSign, unknown: CircleHelp } as const;

/** SpeakerChip (design system): sumber + keyakinan selalu terlihat. Klik = beri/ganti nama untuk seluruh cluster. */
export function SpeakerChip({ name, source, clusterId, confidence, onClick, disabled }: {
  name: string; source: IdentitySource; clusterId: string; confidence: number | null; onClick?: () => void; disabled?: boolean;
}) {
  const { t } = useTranslation();
  const Icon = ICONS[source];
  const solid = source === "voiceprint" || source === "manual";
  const medium = source === "voiceprint" && confidence !== null && confidence < 0.75;
  const label = `${source === "name_mention" ? t("chip.suggest") + " " : ""}${name}, ${t(`chip.${source}`)}${medium ? `, ${t("seg.medium")}` : ""}. ${t("chip.menu")}`;
  return (
    <button type="button" className="mm-chip" data-source={source} disabled={disabled} aria-label={label} title={label}
      style={solid ? { ["--spk" as string]: speakerColor(clusterId) } : undefined} onClick={onClick}>
      <Icon size={14} aria-hidden />
      {source === "name_mention" && <span className="mm-chip__prefix">{t("chip.suggest")}</span>}
      {name}
      {medium && <span className="mm-chip__conf" aria-hidden />}
    </button>
  );
}

/** Baris meta "a / b / c". Garis miring hanya visual; pembaca layar mendengar koma (tanpa itu potongan menempel: "Lt. 35 peserta"). */
export function Meta({ children, className }: { children: ReactNode; className?: string }) {
  const items = Children.toArray(children);
  return (
    <p className={className ? `meta ${className}` : "meta"}>
      {items.map((c, i) => <Fragment key={i}>{i > 0 && <><span className="meta__sep" aria-hidden>/</span><span className="sr-only">, </span></>}{c}</Fragment>)}
    </p>
  );
}

/** Fakta pemrosesan rapat sebagai baris meta; hanya "rahasia" yang diberi warna (token privasi). */
export function StatusBadges({ aiUsage, mode, retentionDays, confidential }: { aiUsage: string; mode: string | null; retentionDays: number; confidential: boolean }) {
  const { t } = useTranslation();
  return (
    <Meta>
      <span>{t(mode === "manual_notes" ? "badge.aiManual" : "badge.aiDefault")}</span>
      {aiUsage === "local-ai" && <span>{t("badge.localAi")}</span>}
      {confidential
        ? <span className="mm-badge mm-badge--privacy">{t("badge.confidential")}</span>
        : mode !== "manual_notes" && <span>{t("badge.retention", { days: retentionDays })}</span>}
    </Meta>
  );
}

export function Toast({ message, onClose }: { message: string; onClose: () => void }) {
  return (
    <div className="toast-slot">
      <div className="mm-toast" role="status" aria-live="polite"><span>{message}</span><button type="button" onClick={onClose} aria-label="Tutup">×</button></div>
    </div>
  );
}

/** tone: privacy HANYA untuk persetujuan/biometrik/hak subjek data (token domain terkunci); danger untuk aksi permanen.
 *  Tone tampil sebagai satu baris teks di atas judul, bukan ikon. */
export function Modal({ open, onOpenChange, title, description, children, tone = "neutral" }: {
  open: boolean; onOpenChange: (o: boolean) => void; title: string; description: string; children: ReactNode;
  tone?: "neutral" | "privacy" | "danger";
}) {
  const { t } = useTranslation();
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="mm-overlay" />
        <Dialog.Content className="mm-dialog mm-dialog--modal">
          {tone !== "neutral" && <p className={`mm-dialog__kicker mm-dialog__kicker--${tone}`}>{t(`modal.${tone}`)}</p>}
          <Dialog.Title asChild><h2>{title}</h2></Dialog.Title>
          <Dialog.Description asChild><p>{description}</p></Dialog.Description>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

/** Beri nama sekali → berlaku untuk semua ucapan cluster (tidak membuat sidik suara). */
export function RenameDialog({ open, onOpenChange, currentName, count, participants, onSubmit }: {
  open: boolean; onOpenChange: (o: boolean) => void; currentName: string; count: number; participants: ReviewParticipant[];
  onSubmit: (body: { participantId?: string; displayName?: string }) => void;
}) {
  const { t } = useTranslation();
  const [choice, setChoice] = useState<string>("");
  const [custom, setCustom] = useState("");
  return (
    <Modal open={open} onOpenChange={onOpenChange} title={t("rename.title")} description={t("rename.desc", { name: currentName, count })}>
      <form className="mm-stack" onSubmit={(e) => {
        e.preventDefault();
        onSubmit(choice === "__custom" ? { displayName: custom } : { participantId: choice });
        onOpenChange(false);
      }}>
        <fieldset className="mm-stack" style={{ border: 0, margin: 0, padding: 0, gap: "var(--space-2)" }}>
          <legend className="sr-only">{t("rename.title")}</legend>
          {participants.map((p) => (
            <label key={p.id} className="mm-row radio-row">
              <input type="radio" name="who" value={p.id} checked={choice === p.id} onChange={() => setChoice(p.id)} />
              {p.displayName}{p.kind === "guest" && <span className="mm-cap">({t("rename.guest")})</span>}
            </label>
          ))}
          <label className="mm-row radio-row">
            <input type="radio" name="who" value="__custom" checked={choice === "__custom"} onChange={() => setChoice("__custom")} />
            {t("rename.custom")}
          </label>
          {choice === "__custom" && <input className="mm-input" aria-label={t("rename.custom")} value={custom} onChange={(e) => setCustom(e.target.value)} maxLength={100} autoFocus />}
        </fieldset>
        <div className="mm-choices">
          <Dialog.Close asChild><button type="button" className="mm-btn mm-btn--secondary">{t("rename.cancel")}</button></Dialog.Close>
          <button type="submit" className="mm-btn mm-btn--primary" disabled={!choice || (choice === "__custom" && !custom.trim())}>{t("rename.submit")}</button>
        </div>
      </form>
    </Modal>
  );
}
