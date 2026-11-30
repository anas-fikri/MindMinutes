"""Kandidat keputusan & tugas + saran nama dari sebutan (kebijakan AI §3.2–3.4). Logika murni, dwibahasa."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from .dates_id import parse_due

COMMIT = re.compile(r"\b(saya akan|nanti saya|biar saya|saya yang|gue yang|aku yang|aku akan|saya siap|i'?ll|i will|i can|let me)\b", re.I)
REQUEST = re.compile(r"\b(tolong|mohon|minta|bisa (?:nggak|gak|enggak|tidak)|harus|perlu|segera|can you|could you|please|need to|make sure)\b", re.I)
TASK = re.compile(r"\b(follow ?up|pic|action item|to-?do|deliverable|kirim|siapkan|cek|update|laporkan|koordinasi)\b", re.I)
DECISION = re.compile(r"\b(diputuskan|disepakati|sepakat|deal ya|oke kita jalan|fix ya|final(?:nya)?|setuju(?: ya)?|agreed|decided|let'?s go with|approved)\b", re.I)
WE = re.compile(r"\b(kita|kami|we)\b", re.I)
FIRST_PERSON = re.compile(r"\b(saya|aku|gue|gua|i)\b", re.I)
HONORIFIC = r"(?:pak|bu|bapak|ibu|mas|mbak|kak|bang|mr\.?|ms\.?)"
TURN_MARK = r"(?:silakan|silahkan|monggo|gimana|bagaimana|go ahead|what do you think)"

ACTION_THRESHOLD = 4
BOOKMARK_WINDOW_S = 30.0


@dataclass
class Turn:
    id: str
    start: float
    end: float
    text: str
    speaker_person_id: str | None
    speaker_name: str | None


@dataclass
class RosterPerson:
    person_id: str | None
    participant_id: str
    name: str

    @property
    def first(self) -> str:
        return re.sub(r"\(.*?\)", "", self.name).strip().split()[0].lower()


@dataclass
class CandidateOut:
    kind: str
    quote: str
    segment_ids: list[str]
    origin: str
    score: int
    matched_rules: list[str] = field(default_factory=list)
    owner_person_id: str | None = None
    owner_name: str | None = None
    owner_source: str | None = None
    due_date: date | None = None


def _addressed(text: str, roster: list[RosterPerson]) -> RosterPerson | None:
    """'Pak Budi, tolong…' / 'Budi, can you…' di awal kalimat."""
    head = text.strip().lower()[:40]
    for r in roster:
        if re.match(rf"^(?:{HONORIFIC}\s+)?{re.escape(r.first)}\b[,.]?", head):
            return r
    return None


def _marked_turns(turns: list[Turn], marks: list[tuple[str, float]], kind: str) -> set[str]:
    """Satu tanda → SATU giliran: yang sedang berlangsung/baru selesai saat tombol ditekan (notulis menekan setelah
    mendengar keputusan). Jendela ±30 dtk lama menandai hampir semua giliran di rapat pendek (bug, 30 Nov 2026)."""
    ids: set[str] = set()
    for k, at in marks:
        if k != kind:
            continue
        during = [t for t in turns if t.start <= at <= t.end + 1.0]
        if during:
            ids.add(max(during, key=lambda t: t.start).id)
            continue
        before = [t for t in turns if t.end <= at and at - t.end <= BOOKMARK_WINDOW_S]
        if before:
            ids.add(max(before, key=lambda t: t.end).id)
    return ids


def find_candidates(turns: list[Turn], roster: list[RosterPerson], meeting_date: date, bookmarks: list[tuple[str, float]]) -> list[CandidateOut]:
    out: list[CandidateOut] = []
    marked_action, marked_decision = _marked_turns(turns, bookmarks, "action"), _marked_turns(turns, bookmarks, "decision")
    for tr in turns:
        txt = tr.text
        # --- tugas ---
        rules, score = [], 0
        if (m := COMMIT.search(txt)):
            rules.append(f"komitmen: '{m.group(0)}'"); score += 2
        if (m := REQUEST.search(txt)):
            rules.append(f"permintaan: '{m.group(0)}'"); score += 2
        if (m := TASK.search(txt)):
            rules.append(f"penanda tugas: '{m.group(0)}'"); score += 1
        due = parse_due(txt, meeting_date)
        if due:
            rules.append(f"tenggat: '{due[1]}'"); score += 2
        marked = tr.id in marked_action
        if marked:
            rules.append("ditandai: Tugas"); score += 3
        if score >= ACTION_THRESHOLD:
            owner = _addressed(txt, roster)
            c = CandidateOut("action", txt, [tr.id], "bookmark" if marked else "rule", score, rules,
                             due_date=due[0] if due else None)
            if owner:
                c.owner_person_id, c.owner_name, c.owner_source = owner.person_id, owner.name, "mentioned"
            elif FIRST_PERSON.search(txt) and COMMIT.search(txt) and tr.speaker_name:
                c.owner_person_id, c.owner_name, c.owner_source = tr.speaker_person_id, tr.speaker_name, "speaker"
            elif WE.search(txt):
                c.matched_rules.append("PIC 'kita' → wajib diisi di review")
            out.append(c)
        # --- keputusan ---
        dm = DECISION.search(txt)
        dmarked = tr.id in marked_decision
        if dm or dmarked:
            r = ([f"leksikon: '{dm.group(0)}'"] if dm else []) + (["ditandai: Keputusan"] if dmarked else [])
            out.append(CandidateOut("decision", txt, [tr.id], "bookmark" if dmarked else "rule", 3 if dmarked else 1, r))
    return out


def name_mentions(turns: list[Turn], roster: list[RosterPerson]) -> dict[int, RosterPerson]:
    """Indeks giliran → orang yang 'dipersilakan' di akhir giliran sebelumnya (bukti LEMAH, hanya saran)."""
    hits: dict[int, RosterPerson] = {}
    for i in range(1, len(turns)):
        tail = " ".join(turns[i - 1].text.lower().split()[-8:])
        for r in roster:
            name = re.escape(r.first)
            if re.search(rf"({HONORIFIC}\s+{name}\b.*{TURN_MARK}|{TURN_MARK}.*{HONORIFIC}?\s*{name}\b|{HONORIFIC}\s+{name}\s*[,.]?\s*$)", tail):
                hits[i] = r
                break
    return hits
