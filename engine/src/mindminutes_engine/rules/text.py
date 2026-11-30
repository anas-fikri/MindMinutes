"""Filter halusinasi ASR (kebijakan AI §3.7) dan koreksi glosarium dwibahasa (§3.1). Logika murni."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Frasa yang terbukti/umum dihalusinasikan ASR pada audio tidak jelas (dikelola admin, bisa ditambah).
HALLUCINATION_PHRASES = [
    r"jangan lupa (?:like|share|subscribe|komen)(?:[,\s]+(?:dan\s+|and\s+)?(?:like|share|subscribe|komen|comment))*",
    r"terima kasih (?:telah|sudah) menonton", r"subtitle (?:oleh|by)\s*\S*",
    r"amara\.org", r"like and subscribe", r"thanks? for watching",
]
_HALLU = re.compile("|".join(HALLUCINATION_PHRASES), re.I)
_ISOLATED = re.compile(r"^\s*(terima kasih|oke|ok|iya|ya|hmm+|he+ ?he+)[.!]?\s*$", re.I)


@dataclass
class AsrSignals:
    avg_logprob: float | None = None
    no_speech_prob: float | None = None
    compression_ratio: float | None = None


@dataclass
class FilterResult:
    text: str
    drop: bool = False
    flags: list[str] = field(default_factory=list)


def filter_hallucination(text: str, sig: AsrSignals | None = None, duration_s: float | None = None) -> FilterResult:
    t = text.strip()
    if not t:
        return FilterResult("", drop=True, flags=["empty"])
    m = _HALLU.search(t)
    if m:
        rest = _HALLU.sub("", t).strip(" .,!-ya")
        if len(rest) < 3:
            return FilterResult("", drop=True, flags=["hallucination_phrase"])
        return FilterResult(t, flags=["hallucination_phrase_partial"])
    flags: list[str] = []
    if sig:
        if sig.compression_ratio is not None and sig.compression_ratio > 2.4:
            flags.append("repetitive")
        if sig.no_speech_prob is not None and sig.avg_logprob is not None and sig.no_speech_prob > 0.6 and sig.avg_logprob < -1.0:
            flags.append("low_confidence_speech")
    if _ISOLATED.match(t) and duration_s is not None and duration_s > 2.5:
        flags.append("isolated_short_phrase")
    return FilterResult(t, flags=flags)


# ---------- glosarium ----------

@dataclass
class GlossaryTerm:
    canonical: str
    variants: list[str] = field(default_factory=list)


# Kata umum ID/EN yang tidak boleh "dikoreksi" fuzzy (diperluas dengan wordlist di produksi).
COMMON_WORDS = set("""
yang dan di ke dari untuk dengan ini itu ada tidak bisa akan sudah belum juga saya kita kami kamu anda dia mereka
ya iya oke nanti besok hari minggu bulan tahun kirim cek update data sistem order mesin bor bensin campur tolong
the and to of in for with on is are be this that we you they it can will please check send
""".split())


def _norm_phon(s: str) -> str:
    s = s.lower()
    s = re.sub(r"ph", "f", s)
    s = re.sub(r"kh", "h", s)
    s = re.sub(r"c(?=[aou])", "k", s)
    s = s.replace("q", "k").replace("v", "f").replace("z", "s")
    return re.sub(r"(.)\1+", r"\1", s)


def jaro_winkler(a: str, b: str) -> float:
    if a == b:
        return 1.0
    la, lb = len(a), len(b)
    if not la or not lb:
        return 0.0
    rng = max(la, lb) // 2 - 1
    ma, mb = [False] * la, [False] * lb
    matches = 0
    for i, ca in enumerate(a):
        for j in range(max(0, i - rng), min(lb, i + rng + 1)):
            if not mb[j] and b[j] == ca:
                ma[i] = mb[j] = True
                matches += 1
                break
    if not matches:
        return 0.0
    k = trans = 0
    for i in range(la):
        if ma[i]:
            while not mb[k]:
                k += 1
            if a[i] != b[k]:
                trans += 1
            k += 1
    jaro = (matches / la + matches / lb + (matches - trans / 2) / matches) / 3
    prefix = 0
    for ca, cb in zip(a[:4], b[:4]):
        if ca != cb:
            break
        prefix += 1
    return jaro + prefix * 0.1 * (1 - jaro)


def correct_glossary(text: str, terms: list[GlossaryTerm], fuzzy_threshold: float = 0.92) -> tuple[str, list[dict]]:
    """(teks, daftar koreksi). Varian eksak dulu; fuzzy fonetik hanya untuk token di luar leksikon umum."""
    corrections: list[dict] = []
    out = text
    for term in terms:
        for v in sorted(term.variants, key=len, reverse=True):
            pat = re.compile(r"(?<![\w-])" + re.escape(v) + r"(?![\w-])", re.I)
            def _sub(m: re.Match[str], c: str = term.canonical) -> str:
                if m.group(0) != c:
                    corrections.append({"from": m.group(0), "to": c, "rule": "variant"})
                return c
            out = pat.sub(_sub, out)
    singles = [t for t in terms if " " not in t.canonical and len(t.canonical) >= 5]
    def _fuzzy(m: re.Match[str]) -> str:
        tok = m.group(0)
        low = tok.lower()
        if low in COMMON_WORDS or len(low) < 5 or any(low == t.canonical.lower() for t in singles):
            return tok
        best = max(singles, key=lambda t: jaro_winkler(_norm_phon(low), _norm_phon(t.canonical)), default=None)
        if best is None:
            return tok
        score = jaro_winkler(_norm_phon(low), _norm_phon(best.canonical))
        ties = [t for t in singles if abs(jaro_winkler(_norm_phon(low), _norm_phon(t.canonical)) - score) < 1e-9]
        if score >= fuzzy_threshold and len(ties) == 1:
            corrections.append({"from": tok, "to": best.canonical, "rule": "fuzzy", "score": round(score, 3)})
            return best.canonical
        return tok
    out = re.sub(r"[A-Za-z][A-Za-z'-]*", _fuzzy, out)
    return out, corrections
