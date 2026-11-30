import { useTranslation } from "react-i18next";
import { Check, Clock } from "lucide-react";
import type { Participant } from "../engine/types";
import { consentSummary } from "../recorder/machine";

const SPK = ["spk-0", "spk-2", "spk-3", "spk-5", "spk-7", "spk-9", "spk-1", "spk-4", "spk-6", "spk-8", "spk-10", "spk-11"];
const initials = (name: string) => name.replace(/\(.*?\)/g, "").trim().split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? "").join("");

/**
 * Daftar check-in persetujuan (D-003).
 * PRIVASI: di layar bersama, "menolak" ditampilkan SAMA dengan "belum setuju",
 * sehingga orang di ruangan tidak bisa tahu siapa yang menolak.
 */
export function ConsentCheckIn({ participants, onToggleAttendance }: {
  participants: Participant[];
  onToggleAttendance: (p: Participant) => void;
}) {
  const { t } = useTranslation();
  const s = consentSummary(participants);
  return (
    <section className="mm-stack" aria-labelledby="ci-title">
      <div className="mm-row" style={{ justifyContent: "space-between" }}>
        <h2 id="ci-title" className="mm-h">{t("checkin.title")}</h2>
        <span className={`mm-badge ${s.notYet ? "mm-badge--warning" : "mm-badge--success"}`} data-testid="consent-summary">
          {s.notYet ? <Clock size={16} aria-hidden /> : <Check size={16} aria-hidden />}
          {s.notYet ? t("checkin.summaryWaiting", { granted: s.granted, present: s.present, notYet: s.notYet }) : t("checkin.summary", { granted: s.granted, present: s.present })}
        </span>
      </div>
      <ul className="mm-people">
        {participants.map((p, i) => {
          const granted = p.recordingConsent === "granted";
          return (
            <li key={p.id} data-present={p.present} style={p.present ? undefined : { opacity: 0.6 }}>
              {p.kind === "guest"
                ? <span className="mm-avatar mm-avatar--unknown" aria-hidden>{initials(p.displayName) || "T"}</span>
                : <span className="mm-avatar" aria-hidden style={{ ["--spk" as string]: `var(--${SPK[i % SPK.length]})` }}>{initials(p.displayName)}</span>}
              <label className="mm-row" style={{ gap: "var(--space-2)", cursor: "pointer" }}>
                <input type="checkbox" checked={p.present} onChange={() => onToggleAttendance(p)} aria-label={`${p.displayName}: ${t("checkin.present")}`} />
                <span>{p.displayName}{p.kind === "guest" && <span className="mm-cap"> · {t("checkin.guest")}</span>}</span>
              </label>
              {p.present
                ? <span className={`mm-status ${granted ? "mm-status--granted" : "mm-status--pending"}`}>
                    {granted ? <Check size={16} aria-hidden /> : <Clock size={16} aria-hidden />}
                    {granted ? t("checkin.granted") : t("checkin.notYet")}
                  </span>
                : <span className="mm-cap">{t("checkin.absent")}</span>}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
