"""Messy-notes tests: bullets, arrows, abbreviations, long notes, and the checker's edge cases. No AI is used."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.fallback import make_basic_quiz
from backend.generate import NotesProblem, chunks, validate_notes
from backend.verify import check_question, split_sentences

SAMPLES = Path(__file__).parent.parent / "samples"
ALL = sorted(SAMPLES.glob("*.txt"))
MESSY = [p for p in ALL if p.name.startswith("messy-")]
BIO = (SAMPLES / "messy-bio-cell-division.txt").read_text()
ECON = (SAMPLES / "messy-econ-supply-demand.txt").read_text()
client = TestClient(app)

Q = {
    "question": "What happens in anaphase?",
    "options": ["Sister chromatids are pulled apart", "Chromosomes line up", "The nuclear envelope breaks down", "DNA is copied"],
    "answer_index": 0,
    "source_quote": "A - anaphase: sister chromatids get pulled apart to opposite poles.",
}


def sents(text):
    return [s.text for s in split_sentences(text)]


# ---- samples ----
def test_there_are_four_new_messy_samples_in_range():
    names = {p.name for p in MESSY}
    assert {"messy-econ-supply-demand.txt", "messy-gov-federalism.txt", "messy-bio-cell-division.txt", "messy-french-revolution.txt"} <= names
    for n in ("messy-econ-supply-demand.txt", "messy-gov-federalism.txt", "messy-bio-cell-division.txt"):
        assert 1500 <= len((SAMPLES / n).read_text()) <= 5000, n
    assert len((SAMPLES / "messy-french-revolution.txt").read_text()) > 5000


@pytest.mark.parametrize("p", ALL, ids=lambda p: p.name)
def test_every_sample_goes_through_the_whole_pipeline(p):
    text = validate_notes(p.read_text())
    ss = split_sentences(text)
    assert ss
    for s in ss:  # positions must point at exactly the sentence text
        assert text[s.start : s.end] == s.text
    assert chunks(text)
    r = make_basic_quiz(text, 5)
    assert len(r["questions"]) >= 3


@pytest.mark.parametrize("p", ALL, ids=lambda p: p.name)
def test_basic_quiz_questions_are_sane(p):
    text = p.read_text()
    for q in make_basic_quiz(text, 5)["questions"]:
        opts = q["options"]
        assert len(opts) == 4 and len({o.lower() for o in opts}) == 4
        assert q["question"].count("_____") == 1
        body = q["question"].removeprefix("Fill in the blank: ")
        assert not body.lstrip().startswith(("-", "*", "=", ">"))
        assert "===" not in body
        answer = opts[q["answer_index"]]
        assert answer.lower() not in body.lower().replace("_____", "")  # answer not left in the question
        assert q["source_quote"].replace(answer, "_____", 1) in q["question"] or answer.lower() in q["source_quote"].lower()
        s, e = q["check"]["span"]
        assert text[s:e] == q["source_quote"]


def test_basic_quiz_skips_headings():
    for q in make_basic_quiz(BIO, 15)["questions"] + make_basic_quiz(ECON, 15)["questions"]:
        assert "CELL DIVISION -" not in q["question"] and "SUPPLY & DEMAND" not in q["question"]
        assert not q["source_quote"].isupper()


def test_basic_quiz_answers_are_not_shouting_caps_when_options_are_not():
    for q in make_basic_quiz(ECON, 15)["questions"]:
        shouted = [o for o in q["options"] if o.isupper() and len(o) > 1]
        assert len(shouted) <= 1


# ---- sentence splitting ----
def test_abbreviations_do_not_split():
    t = "The U.S. Congress meets in D.C. often. Taxes, e.g. income tax, matter. McCulloch v. Maryland was in 1819."
    assert sents(t) == [
        "The U.S. Congress meets in D.C. often.",
        "Taxes, e.g. income tax, matter.",
        "McCulloch v. Maryland was in 1819.",
    ]


def test_decimals_and_amend_do_not_split():
    assert sents("angle is less than 109.5 degrees in water. Next one.") == ["angle is less than 109.5 degrees in water.", "Next one."]
    assert len(sents("The 10th Amend. says powers are reserved. Fine.")) == 2


def test_bullets_arrows_and_fences_are_not_part_of_the_sentence():
    t = "=== BIG IDEAS ===\n- cost down -> supply shifts RIGHT\n* second point\n1) numbered point\n# of buyers"
    assert sents(t) == ["BIG IDEAS", "cost down -> supply shifts RIGHT", "second point", "numbered point", "# of buyers"]


def test_exclamations_and_trailing_parens():
    assert sents("Test thurs!! Know this (really!!): yes.") == ["Test thurs!!", "Know this (really!!): yes."]


def test_blank_and_symbol_only_lines():
    assert sents("\n\n  \n---\n***\n") == []


# ---- chunking and validation ----
def test_long_sample_is_chunked_and_covers_everything():
    t = (SAMPLES / "messy-french-revolution.txt").read_text()
    parts = chunks(t)
    assert len(parts) >= 2
    assert "".join(p for _, p in parts) == t
    assert all(len(p) <= 6000 for _, p in parts)


def test_one_giant_line_is_still_split():
    t = "Word word word. " * 1500  # 24,000 chars, no line breaks
    parts = chunks(t)
    assert len(parts) >= 4 and all(len(p) <= 5000 for _, p in parts)
    assert "".join(p for _, p in parts) == t


def test_blank_lines_only_tail_gives_no_empty_chunk():
    parts = chunks("Real words here. " * 400 + "\n" * 8000)
    assert all(p.strip() for _, p in parts)


def test_validate_handles_tabs_old_mac_newlines_and_nulls():
    body = ("Photosynthesis makes sugar from light.\t" * 15).replace("\t", "\r")
    out = validate_notes(body + "\x00")
    assert "\r" not in out and "\x00" not in out
    with pytest.raises(NotesProblem):
        validate_notes("   \n\t  ")
    with pytest.raises(NotesProblem):
        validate_notes("1 2 3\t4 5 6\n" * 60)


def test_api_basic_quiz_clamps_n_and_reports_empty():
    notes = (SAMPLES / "messy-econ-supply-demand.txt").read_text()
    r = client.post("/api/quiz", json={"notes": notes, "n": -4, "basic": True})
    assert r.status_code == 200 and len(r.json()["questions"]) == 1
    r = client.post("/api/quiz", json={"notes": notes, "n": 999, "basic": True})
    assert r.status_code == 200 and len(r.json()["questions"]) <= 15
    flat = "zzzzqq wwwxxy mmmnnb ppplld. " * 30  # no repeated key terms to hide
    r = client.post("/api/quiz", json={"notes": flat, "n": 5, "basic": True})
    assert r.status_code in (200, 422)
    if r.status_code == 422:
        assert r.json()["message"]


# ---- checker edge cases ----
def test_good_question_on_messy_notes():
    c = check_question(Q, BIO)
    assert c.ok, c.reasons
    assert "anaphase" in BIO[c.span[0] : c.span[1]]


def test_quote_copied_across_a_bullet_line_break():
    q = dict(Q, source_quote="M - metaphase: chromosomes line up at the middle (metaphase plate). M = middle\nA - anaphase: sister chromatids get pulled apart")
    assert check_question(q, BIO).ok


def test_quote_with_odd_whitespace_and_curly_quotes():
    assert check_question(dict(Q, source_quote="A -   anaphase:\n  sister chromatids  get pulled apart to opposite poles."), BIO).ok
    assert check_question(dict(Q, source_quote="“A - anaphase: sister chromatids get pulled apart to opposite poles.”"), BIO).ok
    q = {
        "question": "What does the note say about the word chromosomes in mitosis anaphase?",
        "options": ["Say sister chromatids", "Say nothing", "Say genes", "Say plates"],
        "answer_index": 0,
        "source_quote": "DONT say “chromosomes” split in mitosis anaphase w/o saying SISTER CHROMATIDS",
    }
    assert check_question(q, BIO).ok


def test_answer_index_problems():
    for bad in (4, -1, "0", 0.0, None, True):
        c = check_question(dict(Q, answer_index=bad), BIO)
        assert not c.ok, bad
    assert not check_question({k: v for k, v in Q.items() if k != "answer_index"}, BIO).ok


def test_right_text_but_wrong_index_is_rejected():
    assert not check_question(dict(Q, answer_index=1), BIO).ok  # "Chromosomes line up" is not what anaphase does


def test_missing_and_wrong_type_fields_never_crash():
    assert not check_question({}, BIO).ok
    for field in ("question", "options", "source_quote", "answer_index"):
        broken = {k: v for k, v in Q.items() if k != field}
        assert not check_question(broken, BIO).ok, field
    for junk in (None, "abcd", {"a": 1}, 5, []):
        assert not check_question(dict(Q, options=junk), BIO).ok
    for junk in (None, 5, ["x"]):
        assert not check_question(dict(Q, source_quote=junk), BIO).ok
        assert not check_question(dict(Q, question=junk), BIO).ok


def test_duplicate_and_empty_options():
    assert not check_question(dict(Q, options=["Sister chromatids are pulled apart", "sister CHROMATIDS are pulled   apart", "x", "y"]), BIO).ok
    c = check_question(dict(Q, options=["", "a", "b", "c"], answer_index=0), BIO)
    assert not c.ok and "empty option" in c.reasons


def test_quote_from_a_different_note_is_rejected():
    assert not check_question(Q, ECON).ok
    q = dict(Q, source_quote="price ceiling = legal MAX price.", options=["legal max price", "a1", "b2", "c3"])
    assert check_question(q, ECON).ok
    assert not check_question(q, BIO).ok


def test_one_word_or_huge_quotes_prove_nothing():
    c = check_question(dict(Q, source_quote="A = apart"), BIO)
    assert not c.ok and any("too short" in r for r in c.reasons)
    c = check_question(dict(Q, source_quote=BIO[:2000]), BIO)
    assert not c.ok and any("too long" in r for r in c.reasons)


def test_empty_notes_do_not_crash():
    assert not check_question(Q, "").ok


# ---- known limits (these document what the checker does NOT catch; do not "fix" without a design decision) ----
def test_scrambled_quote_passes_known_limit():
    # The check counts key words, not word order, so a shuffled copy of real words still counts as "found".
    q = dict(Q, source_quote="poles opposite apart pulled get chromatids sister anaphase")
    assert check_question(q, BIO).ok


def test_true_false_answers_fail_known_limit():
    q = {
        "question": "Is trisomy 21 three copies of chromosome 21?",
        "options": ["True", "False", "Maybe", "Never"],
        "answer_index": 0,
        "source_quote": "Down syndrome = 3 copies of chromosome 21 (trisomy 21).",
    }
    assert not check_question(q, BIO).ok  # "true" is not in the quote, so a correct True/False key is rejected


def test_answer_supported_by_neighbor_sentence_passes_known_limit():
    # The answer check looks at the quote's sentence plus up to 2 neighbors, so a wrong key that appears next door can pass.
    q = dict(Q, answer_index=1, options=["DNA is copied", "Chromosomes line up", "Nuclear envelopes reform", "Cells split"],
             source_quote="M - metaphase: chromosomes line up at the middle (metaphase plate).")
    assert check_question(q, BIO).ok  # correct here; the limit is that the window is wider than one sentence
    wrong = dict(q, question="What happens in anaphase?", answer_index=1)
    assert check_question(wrong, BIO).ok  # known limit: it only proves the key is in the notes, not that it fits the question


def test_reworded_quote_with_synonyms_fails_known_limit():
    q = dict(Q, source_quote="in anaphase the sister chromatids are dragged to opposite ends")
    assert not check_question(q, BIO).ok


def test_abbreviation_before_capital_word_at_sentence_end_known_limit():
    # "etc." followed by a capital word is treated as a sentence end; "Mr. Okafor"-style names stay joined.
    assert sents("We saw rocks, etc. Then we left.") == ["We saw rocks, etc.", "Then we left."]
    assert sents("Ask Mr. Okafor about it.") == ["Ask Mr. Okafor about it."]
