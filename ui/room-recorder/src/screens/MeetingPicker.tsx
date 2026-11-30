import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ShieldAlert } from "lucide-react";
import type { EngineClient, Meeting } from "../engine/types";

export function MeetingPicker({ engine, roomId, onOpen }: { engine: EngineClient; roomId: string; onOpen: (m: Meeting) => void }) {
  const { t } = useTranslation();
  const [meetings, setMeetings] = useState<Meeting[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let alive = true;
    engine.listRoomMeetings(roomId).then((m) => alive && setMeetings(m), (e: unknown) => alive && setError(String(e)));
    return () => { alive = false; };
  }, [engine, roomId]);

  if (error) return <p role="alert" className="mm-banner mm-banner--err">{error}</p>;
  if (!meetings) return <p className="mm-muted" aria-busy="true">{t("pick.loading")}</p>;
  return (
    <section className="mm-stack" aria-labelledby="pick-title">
      <h1 id="pick-title" className="mm-h" style={{ fontSize: 24, lineHeight: "32px" }}>{t("pick.title")}</h1>
      {meetings.length === 0 && <p className="mm-muted">{t("pick.empty")}</p>}
      <ul className="meeting-list">
        {meetings.map((m) => (
          <li key={m.id}>
            <div className="mm-row" style={{ gap: "var(--space-4)" }}>
              <span className="meeting-time">{new Date(m.startsAt).toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" })}</span>
              <div className="mm-stack" style={{ gap: 2 }}>
                <strong>{m.title}</strong>
                <span className="mm-cap">{m.roomName} · {m.participants.length} peserta</span>
              </div>
              {m.sensitivity === "confidential" && <span className="mm-badge mm-badge--privacy"><ShieldAlert size={16} aria-hidden />{t("pick.confidential")}</span>}
            </div>
            <button type="button" className="mm-btn mm-btn--primary" onClick={() => onOpen(m)}>{t("pick.open")}</button>
          </li>
        ))}
      </ul>
    </section>
  );
}
