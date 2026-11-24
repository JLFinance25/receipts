from pathlib import Path

from fastapi.testclient import TestClient

from backend import generate, llm
from backend.app import app
from backend.fallback import make_basic_quiz
from backend.verify import check_question

NOTES = (Path(__file__).parent.parent / "samples" / "biology-photosynthesis.txt").read_text()
client = TestClient(app)

GOOD = {
    "question": "Where do the light-dependent reactions happen?",
    "options": ["In the stroma", "In the thylakoid membranes", "In the nucleus", "In the stomata"],
    "answer_index": 1,
    "source_quote": "The light-dependent reactions happen in the thylakoid membranes.",
    "explanation": "The notes say so.",
}


def test_good_question_passes_and_points_at_notes():
    c = check_question(GOOD, NOTES)
    assert c.ok, c.reasons
    s, e = c.span
    assert "thylakoid membranes" in NOTES[s:e]


def test_invented_quote_is_rejected():
    q = dict(GOOD, source_quote="Photosynthesis was discovered by Jan Ingenhousz in 1779.")
    c = check_question(q, NOTES)
    assert not c.ok and any("not found" in r for r in c.reasons)


def test_wrong_answer_key_is_rejected():
    q = dict(GOOD, answer_index=2)  # "In the nucleus" is not in the quoted passage
    c = check_question(q, NOTES)
    assert not c.ok and any("not supported" in r for r in c.reasons)


def test_bad_shape_is_rejected():
    assert not check_question(dict(GOOD, options=["a", "b"]), NOTES).ok
    assert not check_question(dict(GOOD, answer_index=7), NOTES).ok
    assert not check_question(dict(GOOD, options=["x", "x", "y", "z"]), NOTES).ok


def test_small_copy_slip_still_found():
    # case, hyphen and one changed word: still counts as copied from the notes
    q = dict(GOOD, source_quote="the light dependent reactions happen in the thylakoid membrane")
    assert check_question(q, NOTES).ok


def test_heavy_rewording_is_rejected_known_limit():
    # Design choice: quotes must be (nearly) word for word. A true but reworded quote is rejected.
    q = dict(GOOD, source_quote="the light dependent reactions take place in the thylakoid membranes")
    assert not check_question(q, NOTES).ok


def test_answer_in_notes_but_not_answering_question_passes_known_limit():
    # Found in the Nov 23 R2 run (eval/r2/bio2.json): the checker proves the marked answer is in the notes,
    # not that it answers the question. Oxygen is a by-product, not the "primary function". It still passes.
    q = {
        "question": "What is the primary function of the light-dependent reactions?",
        "options": [
            "To release oxygen as a by-product by splitting water molecules",
            "To allow carbon dioxide to enter through the stomata",
            "To fix carbon dioxide into sugar using ATP and NADPH",
            "To use glucose and oxygen to release energy",
        ],
        "answer_index": 0,
        "source_quote": "They use light to split water molecules, which releases oxygen as a by-product.",
        "explanation": "",
    }
    assert check_question(q, NOTES).ok


def test_basic_quiz_without_ai():
    r = make_basic_quiz(NOTES, 5)
    assert len(r["questions"]) >= 3
    for q in r["questions"]:
        assert "_____" in q["question"]
        s, e = q["check"]["span"]
        assert NOTES[s:e] == q["source_quote"]


def test_short_notes_rejected_with_message():
    r = client.post("/api/quiz", json={"notes": "photosynthesis makes sugar", "n": 5})
    assert r.status_code == 400 and "too short" in r.json()["message"]


def test_symbol_junk_rejected():
    r = client.post("/api/quiz", json={"notes": "%$#@ 1234 5678 " * 40, "n": 5})
    assert r.status_code == 400 and "readable text" in r.json()["message"]


def test_service_down_gives_503_and_basic_option(monkeypatch):
    def down(*a, **k):
        raise llm.ServiceDown("Could not reach the AI model server (ConnectError).")

    monkeypatch.setattr(llm, "chat_json", down)
    r = client.post("/api/quiz", json={"notes": NOTES, "n": 3})
    assert r.status_code == 503 and "basic quiz" in r.json()["message"]
    r2 = client.post("/api/quiz", json={"notes": NOTES, "n": 3, "basic": True})
    assert r2.status_code == 200 and r2.json()["questions"]


def test_checker_filters_fake_ai_output(monkeypatch):
    bad = dict(GOOD, question="Who discovered photosynthesis?", source_quote="Jan Ingenhousz found it in 1779.")
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"questions": [GOOD, bad]})
    r = generate.make_quiz(NOTES, 1)
    assert [q["question"] for q in r["questions"]] == [GOOD["question"]]
    assert any("Who discovered" in d["question"] for d in r["dropped"])


def test_bad_json_is_retried_once(monkeypatch):
    calls = {"n": 0}

    def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise llm.BadOutput("The AI reply was not valid JSON.")
        return {"questions": [GOOD]}

    monkeypatch.setattr(llm, "chat_json", flaky)
    r = generate.make_quiz(NOTES, 1)
    assert r["questions"] and calls["n"] == 2


def test_long_notes_are_chunked():
    long = (NOTES + "\n") * 8
    assert len(generate.chunks(long)) >= 2


def test_basic_quiz_all_samples_no_crash():
    # regression: hyphenated names like "Atkinson-Shiffrin" crashed the backup quiz (found Nov 22)
    for p in (Path(__file__).parent.parent / "samples").glob("*.txt"):
        r = make_basic_quiz(p.read_text(), 5)
        assert len(r["questions"]) >= 3, p.name


def test_swapped_answer_key_is_caught():
    # Real case from the Nov 22 eval: the AI marked "retroactive" but the notes say "proactive".
    notes = ("Interference explains a lot of forgetting. Proactive interference happens when old information "
             "makes it harder to learn new information. Retroactive interference is the opposite.")
    q = {"question": "When old information makes it harder to learn new information, this is what type of interference?",
         "options": ["working memory", "retroactive interference", "retrieval", "proactive interference"],
         "answer_index": 1,
         "source_quote": "Proactive interference happens when old information makes it harder to learn new information."}
    c = check_question(q, notes)
    assert not c.ok and any("fits the notes better" in r for r in c.reasons)
    q["answer_index"] = 3
    assert check_question(q, notes).ok


def test_fifth_option_is_trimmed(monkeypatch):
    # Nov 23 eval: on the econ notes the model sometimes returned 5 options. Keep the marked one + 3 others.
    q = {"question": "Q?", "options": ["a", "b", "c", "d", "e"], "answer_index": 4, "source_quote": "x", "explanation": "y"}
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"questions": [dict(q)]})
    out = generate._ask("notes", 1, None, [], 0)[0]
    assert len(out["options"]) == 4 and out["options"][out["answer_index"]] == "e"
    q2 = dict(q, answer_index=1)
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"questions": [dict(q2)]})
    out = generate._ask("notes", 1, None, [], 0)[0]
    assert len(out["options"]) == 4 and out["options"][out["answer_index"]] == "b"
