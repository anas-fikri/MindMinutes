"""Data demo (fiktif) — sama dengan mock engine di perekam, supaya UI bisa langsung disambungkan."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from .config import get_settings
from .models import ConsentRecord, GlossaryEntry, Meeting, Participant, Person, Room

PEOPLE = [("u-rina", "Rina Wulandari"), ("u-budi", "Budi Santoso"), ("u-andi", "Andi Pratama"),
          ("u-sari", "Sari Dewi"), ("u-yudi", "Yudi Hartono"), ("u-dewi", "Dewi Lestari")]
GLOSSARY = [
    ("linehaul", ["lain hol", "lainhaul", "line hol"], "en"), ("follow up", ["folo ap", "follow ap", "folow up"], "en"),
    ("deadline", ["dedlain", "ded line"], "en"), ("manifest", ["manifes"], "id"), ("POD", ["pi o di", "p o d"], "en"),
    ("AWB", ["a w b", "ei dabelyu bi"], "en"), ("COD", ["si o di"], "en"), ("Rungkut", [], "id"), ("Surabaya", [], "id"),
]


def seed_demo(s: Session) -> dict:
    tz = ZoneInfo(get_settings().timezone)
    today = datetime.now(tz)
    at = lambda h, m: datetime(today.year, today.month, today.day, h, m, tzinfo=tz)  # noqa: E731
    if s.get(Room, "room-merapi-3"):
        return {"skipped": True}
    s.add(Room(id="room-merapi-3", name="Ruang Merapi · Lt. 3"))
    for pid, name in PEOPLE:
        s.add(Person(id=pid, display_name=name))
    s.flush()
    # Persetujuan rekaman standing (D-003): semua setuju kecuali Dewi. Voiceprint opsional: Rina, Budi, Sari, Yudi.
    for pid, _ in PEOPLE:
        s.add(ConsentRecord(subject_key=f"person:{pid}", purpose="recording", scope="standing", granted=pid != "u-dewi",
                            notice_version="v1.2", channel="app"))
        if pid in ("u-rina", "u-budi", "u-sari", "u-yudi"):
            s.add(ConsentRecord(subject_key=f"person:{pid}", purpose="voiceprint", scope="standing", granted=True,
                                notice_version="v1.2", channel="app"))
    ops = Meeting(id="m-ops", room_id="room-merapi-3", title="Rapat Operasional Hub Surabaya", starts_at=at(9, 0),
                  agenda="- Volume linehaul minggu ini\n- Armada tambahan\n- POD pending Rungkut")
    for i, pid in enumerate(["u-rina", "u-budi", "u-andi", "u-sari", "u-yudi"]):
        ops.participants.append(Participant(person_id=pid, display_name=dict(PEOPLE)[pid], kind="employee", sort_order=i))
    ops.participants.append(Participant(id="g-1", display_name="Tamu 1 (vendor armada)", kind="guest", sort_order=9))
    sla = Meeting(id="m-sla", room_id="room-merapi-3", title="Review SLA Pengiriman Mingguan", starts_at=at(13, 30),
                  sensitivity="confidential", retention_days_audio=7)
    for i, pid in enumerate(["u-rina", "u-dewi", "u-yudi"]):
        sla.participants.append(Participant(person_id=pid, display_name=dict(PEOPLE)[pid], kind="employee", sort_order=i))
    s.add_all([ops, sla])
    for canonical, variants, lang in GLOSSARY:
        s.add(GlossaryEntry(canonical=canonical, variants=variants, lang=lang))
    s.flush()
    return {"rooms": 1, "people": len(PEOPLE), "meetings": 2, "glossary": len(GLOSSARY)}
