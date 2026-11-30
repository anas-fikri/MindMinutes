"""Parser tenggat Indonesia–Inggris, relatif ke tanggal rapat (kebijakan AI §3.5).

dateparser 1.5 diuji gagal untuk: lusa, Jumat depan, minggu depan, akhir bulan, N hari lagi, end of month.
Aturan itu ditangani di sini. Sisanya (tanggal absolut, "by Friday") diteruskan ke dateparser.
"""
from __future__ import annotations

import calendar
import re
from datetime import date, datetime, timedelta

DAYS_ID = {"senin": 0, "selasa": 1, "rabu": 2, "kamis": 3, "jumat": 4, "jum'at": 4, "sabtu": 5, "minggu": 6, "ahad": 6}
DAYS_EN = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
MONTHS = {"januari": 1, "jan": 1, "februari": 2, "feb": 2, "maret": 3, "mar": 3, "april": 4, "apr": 4, "mei": 5, "juni": 6, "jun": 6,
          "juli": 7, "jul": 7, "agustus": 8, "agu": 8, "agt": 8, "september": 9, "sep": 9, "oktober": 10, "okt": 10,
          "november": 11, "nov": 11, "desember": 12, "des": 12}
NUMS = {"satu": 1, "se": 1, "dua": 2, "tiga": 3, "empat": 4, "lima": 5, "enam": 6, "tujuh": 7, "delapan": 8, "sembilan": 9,
        "sepuluh": 10, "sebelas": 11, "dua belas": 12, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
_NUM = r"(\d{1,2}|dua belas|satu|dua|tiga|empat|lima|enam|tujuh|delapan|sembilan|sepuluh|sebelas|one|two|three|four|five)"
_DAY = "|".join(sorted({*DAYS_ID, *DAYS_EN}, key=len, reverse=True)).replace("'", "'?")


def _n(tok: str) -> int:
    return int(tok) if tok.isdigit() else NUMS[tok]


def _next_weekday(base: date, wd: int, *, strictly_after: bool = True) -> date:
    delta = (wd - base.weekday()) % 7
    if delta == 0 and strictly_after:
        delta = 7
    return base + timedelta(days=delta)


def _business_day_back(d: date) -> date:
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _business_day_fwd(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def _add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


DEADLINE_MARK = re.compile(r"\b(deadline(?:-?nya)?|paling lambat|selambat-?lambatnya|sebelum|tenggat(?:nya)?|batas(?: waktu)?(?:nya)?|due|by)\b", re.I)
START_PHRASE = re.compile(r"\b(mulai|sejak|dari|from|starting)\s+(?:hari\s+|tanggal\s+)?[\w']+", re.I)


def parse_due(text: str, base: date) -> tuple[date, str] | None:
    """(tanggal, ungkapan) atau None. Tanggal setelah penanda tenggat diprioritaskan; "mulai Senin" bukan tenggat."""
    m = DEADLINE_MARK.search(text)
    if m:
        after = text[m.start():] if m.group(1).lower() == "by" else text[m.end():]
        if (r := _parse(after, base)):
            return r
    return _parse(START_PHRASE.sub(" ", text), base)


def _parse(text: str, base: date) -> tuple[date, str] | None:
    t = " " + re.sub(r"\s+", " ", text.lower()) + " "

    if m := re.search(r"\b(?:tanggal|tgl\.?)\s*(\d{1,2})(?:\s+(" + "|".join(MONTHS) + r"))?\b", t):
        day = int(m.group(1))
        month = MONTHS[m.group(2)] if m.group(2) else base.month
        try:
            d = date(base.year, month, day)
        except ValueError:
            d = None
        if d and d < base:
            d = date(base.year + 1, month, day) if m.group(2) else _add_months(d, 1)
        if d:
            return d, m.group(0).strip()
    if m := re.search(r"\b(lusa)\b", t):
        return base + timedelta(days=2), m.group(1)
    if m := re.search(r"\b(besok|tomorrow)\b", t):
        return base + timedelta(days=1), m.group(1)
    if m := re.search(r"\b(hari ini|today|eod|end of day)\b", t):
        return base, m.group(1)
    if m := re.search(_NUM + r"\s+(hari|minggu|pekan|bulan|days?|weeks?|months?)\s+(?:lagi|ke depan|from now)\b", t):
        n, unit = _n(m.group(1)), m.group(2)
        if unit.startswith(("hari", "day")):
            return base + timedelta(days=n), m.group(0).strip()
        if unit.startswith(("minggu", "pekan", "week")):
            return base + timedelta(weeks=n), m.group(0).strip()
        return _add_months(base, n), m.group(0).strip()
    if m := re.search(r"\b(akhir bulan|end of (?:the )?month|eom)\b", t):
        last = date(base.year, base.month, calendar.monthrange(base.year, base.month)[1])
        return _business_day_back(last), m.group(1)
    if m := re.search(r"\b(awal bulan depan|early next month)\b", t):
        return _business_day_fwd(_add_months(base.replace(day=1), 1)), m.group(1)
    if m := re.search(r"\b(akhir minggu|akhir pekan ini|eow|end of (?:the )?week)\b", t):
        return _next_weekday(base, 4, strictly_after=False), m.group(1)
    # "minggu depan" = pekan depan (Senin). Hanya "hari minggu depan" berarti hari Minggu.
    if m := re.search(r"(?<!hari )\b(minggu depan|pekan depan|next week)\b", t):
        return base - timedelta(days=base.weekday()) + timedelta(days=7), m.group(1)
    if m := re.search(r"\b(" + _DAY + r")\s+(depan|minggu depan)\b|\bnext\s+(" + _DAY + r")\b", t):
        name = (m.group(1) or m.group(3)).replace("'", "")
        wd = DAYS_ID.get(name, DAYS_EN.get(name))
        if wd is not None:
            this_week_monday = base - timedelta(days=base.weekday())
            return this_week_monday + timedelta(days=7 + wd), m.group(0).strip()
    if m := re.search(r"\b(?:hari\s+|by\s+|on\s+|paling lambat\s+(?:hari\s+)?)?(" + _DAY + r")\b", t):
        name = m.group(1).replace("'", "")
        if name == "minggu" and not re.search(r"\bhari minggu\b", t):
            pass  # "minggu" ambigu (week vs Sunday): hanya dianggap hari bila "hari minggu"
        else:
            wd = DAYS_ID.get(name, DAYS_EN.get(name))
            if wd is not None:
                return _next_weekday(base, wd, strictly_after=True), m.group(0).strip()

    try:  # tanggal absolut ("5 Des", "12/12") lewat dateparser
        from dateparser.search import search_dates
        found = search_dates(text, languages=["id", "en"], settings={
            "RELATIVE_BASE": datetime.combine(base, datetime.min.time()), "PREFER_DATES_FROM": "future", "DATE_ORDER": "DMY",
            "REQUIRE_PARTS": ["day"]})
        for phrase, dt in found or []:
            if any(ch.isdigit() for ch in phrase) and dt.date() >= base:
                return dt.date(), phrase
    except Exception:  # pragma: no cover - dateparser opsional di jalur ini
        pass
    return None
