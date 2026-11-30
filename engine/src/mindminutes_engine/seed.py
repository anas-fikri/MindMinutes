"""Data demo (fiktif) — sama dengan mock engine di perekam, supaya UI bisa langsung disambungkan."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from .config import get_settings
from .models import ConsentRecord, GlossaryEntry, Meeting, Participant, Person, Room, AllowedDomain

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
        s.add(Person(id=pid, display_name=name, email=f"{pid.removeprefix('u-')}@mindminutes.example"))
    s.add(AllowedDomain(domain="mindminutes.example", added_by="seed"))  # domain fiktif untuk demo daftar/masuk email
    s.flush()
    # Persetujuan rekaman standing (D-003): semua setuju kecuali Dewi. Voiceprint opsional: Rina, Budi, Sari, Yudi.
    for pid, _ in PEOPLE:
        s.add(ConsentRecord(subject_key=f"person:{pid}", purpose="recording", scope="standing", granted=pid != "u-dewi",
                            notice_version="v1.2", channel="app"))
        if pid in ("u-rina", "u-budi", "u-sari", "u-yudi"):
            s.add(ConsentRecord(subject_key=f"person:{pid}", purpose="voiceprint", scope="standing", granted=True,
                                notice_version="v1.2", channel="app"))
    ops = Meeting(id="m-ops", room_id="room-merapi-3", title="Rapat Operasional Hub Surabaya", starts_at=at(9, 0), organizer_person_id="u-rina",
                  agenda="- Volume linehaul minggu ini\n- Armada tambahan\n- POD pending Rungkut")
    for i, pid in enumerate(["u-rina", "u-budi", "u-andi", "u-sari", "u-yudi"]):
        ops.participants.append(Participant(person_id=pid, display_name=dict(PEOPLE)[pid], kind="employee", sort_order=i))
    ops.participants.append(Participant(id="g-1", display_name="Tamu 1 (vendor armada)", kind="guest", sort_order=9))
    sla = Meeting(id="m-sla", room_id="room-merapi-3", title="Review SLA Pengiriman Mingguan", starts_at=at(13, 30),
                  sensitivity="confidential", retention_days_audio=7, organizer_person_id="u-rina")
    for i, pid in enumerate(["u-rina", "u-dewi", "u-yudi"]):
        sla.participants.append(Participant(person_id=pid, display_name=dict(PEOPLE)[pid], kind="employee", sort_order=i))
    s.add_all([ops, sla])
    for canonical, variants, lang in GLOSSARY:
        s.add(GlossaryEntry(canonical=canonical, variants=variants, lang=lang))
    s.flush()
    return {"rooms": 1, "people": len(PEOPLE), "meetings": 2, "glossary": len(GLOSSARY)}


REVIEW_SEGMENTS = [  # (cluster, mulai, selesai, teks, sumber identitas, person_id, nama, keyakinan, overlap, koreksi)
    ("spk_0", 0.5, 6.5, "Untuk minggu ini volume linehaul Surabaya naik dua belas persen. Pak Andi, silakan update soal armada.", "voiceprint", "u-rina", "Rina Wulandari", 0.82, False, [{"from": "lain hol", "to": "linehaul", "rule": "variant"}]),
    ("spk_1", 7.0, 13.0, "Oke, kita sepakat tambah dua truk mulai Senin. Nanti saya follow up ke vendor, deadline-nya Jumat ya.", "name_mention", "u-andi", "Andi Pratama", None, False, [{"from": "folo ap", "to": "follow up", "rule": "variant"}]),
    ("spk_2", 13.5, 17.0, "Iya, POD yang pending di Rungkut juga perlu dicek.", "voiceprint", "u-budi", "Budi Santoso", 0.68, True, []),
    ("spk_0", 17.5, 23.0, "Pak Budi, tolong cek empat belas POD pending di Rungkut besok, laporkan di grup.", "voiceprint", "u-rina", "Rina Wulandari", 0.85, False, []),
    ("spk_3", 23.5, 26.5, "Setuju.", "unknown", None, "Pembicara 1", None, False, []),
    ("spk_2", 27.0, 30.0, "Siap, besok pagi saya kirim laporannya.", "voiceprint", "u-budi", "Budi Santoso", 0.74, False, []),
    ("spk_0", 30.5, 37.0, "Oke, final ya. Biaya tambahan armada maksimal dua puluh lima juta per bulan.", "voiceprint", "u-rina", "Rina Wulandari", 0.80, False, []),
]


def seed_review_sample(s: Session) -> dict:
    """Rapat kemarin yang sudah diproses pipeline (data fiktif) → untuk demo & tes aplikasi review."""
    import io
    import wave
    from datetime import timedelta

    import numpy as np

    from .models import Bookmark, Candidate, Chunk, Recording, Segment, utcnow
    from .rules import RosterPerson, Turn, find_candidates
    from .storage import audio_store

    if s.get(Meeting, "m-ops-kemarin"):
        return {"skipped": True}
    tz = ZoneInfo(get_settings().timezone)
    y = datetime.now(tz) - timedelta(days=1)
    m = Meeting(id="m-ops-kemarin", room_id="room-merapi-3", title="Rapat Operasional Hub Surabaya (kemarin)",
                starts_at=datetime(y.year, y.month, y.day, 9, 0, tzinfo=tz), organizer_person_id="u-rina", status="ready_for_review",
                mode="recorded", agenda="- Volume linehaul\n- Armada tambahan\n- POD pending Rungkut")
    for i, pid in enumerate(["u-rina", "u-budi", "u-andi", "u-sari"]):
        m.participants.append(Participant(person_id=pid, display_name=dict(PEOPLE)[pid], kind="employee", sort_order=i))
    m.participants.append(Participant(display_name="Tamu 1 (vendor armada)", kind="guest", sort_order=9))
    s.add(m)
    s.flush()
    rec = Recording(meeting_id=m.id, status="processed", total_chunks=1, finished_at=utcnow())
    s.add(rec)
    s.flush()
    # audio sintetis (nada per pembicara) supaya "putar dari sumber" bisa dicoba
    sr, total = 16000, 38.0
    x = np.zeros(int(total * sr), np.float32)
    freq = {"spk_0": 220.0, "spk_1": 330.0, "spk_2": 440.0, "spk_3": 550.0}
    for cl, a, b, *_ in REVIEW_SEGMENTS:
        t = np.arange(int((b - a) * sr)) / sr
        x[int(a * sr): int(a * sr) + len(t)] = 0.2 * np.sin(2 * np.pi * freq[cl] * t)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((x * 32767).astype(np.int16).tobytes())
    path = f"{rec.id}/000000.bin"
    size, digest = audio_store().write(path, buf.getvalue())
    s.add(Chunk(recording_id=rec.id, seq=0, path=path, size=size, sha256=digest, mime="audio/wav"))
    segs = []
    for cl, a, b, text, src, pid, name, conf, ov, corr in REVIEW_SEGMENTS:
        sg = Segment(meeting_id=m.id, start=a, end=b, text=text, cluster_id=cl, person_id=pid, display_name=name, identity_source=src,
                     confidence=conf, overlap=ov, needs_review=src in ("name_mention", "unknown") or ov or (conf is not None and conf < 0.75),
                     flags=(["isolated_short_phrase"] if text == "Setuju." else []) + (["glossary_fixed"] if corr else []), corrections=corr)
        s.add(sg); segs.append(sg)
    s.flush()
    s.add(Bookmark(id="bm-sample-decision", meeting_id=m.id, kind="decision", at=10.0))
    roster = [RosterPerson(p.person_id, p.id, p.display_name) for p in m.participants]
    turns = [Turn(sg.id, sg.start, sg.end, sg.text, sg.person_id, sg.display_name if sg.person_id else None) for sg in segs]
    cands = find_candidates(turns, roster, m.starts_at.date(), [("decision", 10.0)])
    by_person = {p.person_id: p for p in m.participants if p.person_id}
    for c in cands:
        owner_pid = by_person[c.owner_person_id].id if c.owner_person_id in by_person else None
        s.add(Candidate(meeting_id=m.id, kind=c.kind, quote=c.quote, segment_ids=c.segment_ids, owner_person_id=c.owner_person_id,
                        owner_participant_id=owner_pid, owner_name=c.owner_name, owner_source=c.owner_source, due_date=c.due_date,
                        matched_rules=c.matched_rules, score=c.score, origin=c.origin))
    s.flush()
    return {"meeting": m.id, "segments": len(segs), "candidates": len(cands)}
