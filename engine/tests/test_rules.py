from datetime import date

import pytest

from mindminutes_engine.rules import (
    AsrSignals, GlossaryTerm, RosterPerson, Turn, correct_glossary, filter_hallucination, find_candidates, name_mentions, parse_due,
)

MON = date(2026, 11, 30)  # Senin


@pytest.mark.parametrize("text,expected", [
    ("kirim besok ya", date(2026, 12, 1)),
    ("paling lambat lusa", date(2026, 12, 2)),            # dateparser gagal
    ("deadline-nya Jumat ya", date(2026, 12, 4)),
    ("Jumat depan saja", date(2026, 12, 11)),            # dateparser gagal
    ("minggu depan kita bahas", date(2026, 12, 7)),       # dateparser gagal
    ("selesai akhir bulan", date(2026, 11, 30)),          # dateparser gagal (hari kerja terakhir Nov 2026 = Senin 30)
    ("tiga hari lagi", date(2026, 12, 3)),                # dateparser gagal
    ("2 minggu lagi", date(2026, 12, 14)),
    ("awal bulan depan", date(2026, 12, 1)),
    ("tanggal 5 Desember", date(2026, 12, 5)),
    ("tanggal 3", date(2026, 12, 3)),                     # tanggal lewat → bulan berikutnya
    ("can you follow up by Friday?", date(2026, 12, 4)),
    ("next Monday please", date(2026, 12, 7)),
    ("end of month", date(2026, 11, 30)),
    ("EOD ya", date(2026, 11, 30)),
])
def test_parse_due(text, expected):
    got = parse_due(text, MON)
    assert got is not None, text
    assert got[0] == expected


def test_parse_due_none_and_minggu_ambiguity():
    assert parse_due("kita bahas soal armada", MON) is None
    # "minggu" tanpa "hari" = pekan, bukan hari Minggu
    assert parse_due("minggu ini volume naik", MON) is None
    assert parse_due("hari Minggu saya libur", MON)[0] == date(2026, 12, 6)


def test_hallucination_filter():
    assert filter_hallucination("Jangan lupa like, share, dan subscribe ya!").drop
    assert filter_hallucination("Terima kasih telah menonton.").drop
    r = filter_hallucination("Oke manifest sudah dikirim, jangan lupa like")
    assert not r.drop and "hallucination_phrase_partial" in r.flags
    assert "repetitive" in filter_hallucination("ya ya ya ya ya", AsrSignals(compression_ratio=3.1)).flags
    assert "isolated_short_phrase" in filter_hallucination("terima kasih", duration_s=6.0).flags
    assert filter_hallucination("Volume linehaul naik 12%").flags == []


TERMS = [
    GlossaryTerm("linehaul", ["lain hol", "lainhaul", "line hol"]),
    GlossaryTerm("follow up", ["folo ap", "follow ap", "folow up"]),
    GlossaryTerm("deadline", ["dedlain", "ded line"]),
    GlossaryTerm("manifest", ["manifes"]),
    GlossaryTerm("Rungkut", []),
]


def test_glossary_variants_and_fuzzy():
    out, corr = correct_glossary("Volume lain hol naik, nanti saya folo ap, dedlain Jumat", TERMS)
    assert out == "Volume linehaul naik, nanti saya follow up, deadline Jumat"
    assert {c["to"] for c in corr} == {"linehaul", "follow up", "deadline"}
    out, corr = correct_glossary("cek hub Rungkud", TERMS)  # fuzzy fonetik
    assert out == "cek hub Rungkut" and corr[0]["rule"] == "fuzzy"


def test_glossary_does_not_anglicize_indonesian():
    # Temuan riset: Whisper mengubah "mesin bor" → "board". Aturan tidak boleh memperparah.
    out, corr = correct_glossary("lagi order mesin bor dan bensin campur", TERMS)
    assert out == "lagi order mesin bor dan bensin campur" and corr == []


ROSTER = [RosterPerson("u-rina", "p1", "Rina Wulandari"), RosterPerson("u-andi", "p2", "Andi Pratama"), RosterPerson("u-budi", "p3", "Budi Santoso")]


def test_candidates_action_with_speaker_owner_and_due():
    turns = [Turn("s1", 761, 766, "Oke, nanti saya follow up ke vendor, deadline-nya Jumat ya.", "u-andi", "Andi Pratama")]
    c = [x for x in find_candidates(turns, ROSTER, MON, []) if x.kind == "action"][0]
    assert c.owner_person_id == "u-andi" and c.owner_source == "speaker"
    assert c.due_date == date(2026, 12, 4)
    assert c.origin == "rule" and c.score >= 4
    assert any("komitmen" in r for r in c.matched_rules)


def test_candidates_addressed_owner_and_bookmark():
    turns = [Turn("s2", 100, 104, "Pak Budi, tolong cek 14 POD pending di Rungkut besok.", "u-rina", "Rina Wulandari")]
    c = [x for x in find_candidates(turns, ROSTER, MON, [("action", 110.0)]) if x.kind == "action"][0]
    assert c.owner_person_id == "u-budi" and c.owner_source == "mentioned"
    assert c.origin == "bookmark" and c.due_date == date(2026, 12, 1)


def test_candidates_decision_and_we_owner():
    turns = [Turn("s3", 50, 55, "Oke kita sepakat tambah dua truk mulai Senin, kita yang kirim.", None, None)]
    cands = find_candidates(turns, ROSTER, MON, [])
    assert any(c.kind == "decision" for c in cands)
    acts = [c for c in cands if c.kind == "action"]
    assert not acts or acts[0].owner_person_id is None


def test_name_mention_suggestion():
    turns = [Turn("a", 0, 5, "Volume naik dua belas persen. Pak Andi, silakan update soal armada.", "u-rina", "Rina"),
             Turn("b", 5, 9, "Iya, armada kita tambah dua.", None, None)]
    assert name_mentions(turns, ROSTER)[1].person_id == "u-andi"


def test_due_prefers_deadline_marker_over_start_date():
    t = "Oke, kita sepakat tambah dua truk mulai Senin. Nanti saya follow up ke vendor, deadline-nya Jumat ya."
    assert parse_due(t, MON)[0] == date(2026, 12, 4)
    assert parse_due("armada tambahan mulai Senin", MON) is None
    assert parse_due("kirim laporan sebelum tanggal 10", MON)[0] == date(2026, 12, 10)


def test_one_bookmark_marks_one_turn():
    turns = [Turn(f"t{i}", i * 6.0, i * 6.0 + 5, f"Kalimat ke-{i} soal armada.", None, None) for i in range(7)]
    cands = find_candidates(turns, ROSTER, MON, [("decision", 10.0)])  # ditekan saat giliran t1 (6–11 dtk)
    marked = [c for c in cands if "ditandai: Keputusan" in c.matched_rules]
    assert [c.segment_ids for c in marked] == [["t1"]]
