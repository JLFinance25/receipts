"""Tests for the Nov 27 fixes (review findings): chunk spread, duplicate counting, AI-server errors,
highlight offsets after notes are cleaned, and the hand-check total on the proof page."""
import re
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import generate, llm
from backend.app import app

ADJ = ["red", "quiet", "copper", "silver", "northern", "eastern", "hidden", "frozen", "golden", "rapid",
       "gentle", "ancient", "modern", "narrow", "broad", "sunny"]
NOUN = ["falcon", "river", "harbor", "meadow", "canyon", "lantern", "orchard", "glacier", "market", "bridge",
        "garden", "tower", "valley", "island", "forest", "castle"]


def long_notes():
    lines = [f"The {a} {n} station has a blue roof." for a in ADJ for n in NOUN]  # 256 sentences
    return "\n".join(lines)


def fake_ai(system, user, model=None, temperature=0.4):
    """Answers like a well-behaved model: n good questions, each quoting a sentence of the chunk it was given."""
    n = int(re.search(r"Write (\d+) questions", user).group(1))
    text = user.split("<<<\n", 1)[1].rsplit("\n>>>", 1)[0]
    avoid = set(re.findall(r"^- (.*)$", user.split("NOTES:")[0], re.M))
    out = []
    for sent in [s for s in text.split("\n") if s.strip()]:
        name = re.match(r"The (.*) station", sent).group(1)
        q = f"What color is the roof of the {name} station?"
        if q in avoid:
            continue
        out.append({"question": q, "options": ["blue", "red", "green", "yellow"], "answer_index": 0,
                    "source_quote": sent, "explanation": "From the notes."})
        if len(out) == n:
            break
    return {"questions": out}


def test_long_notes_quiz_uses_every_chunk(monkeypatch):
    notes = long_notes()
    parts = generate.chunks(notes)
    assert len(parts) >= 2
    monkeypatch.setattr(llm, "chat_json", fake_ai)
    res = generate.make_quiz(notes, n=5)
    assert len(res["questions"]) == 5
    starts = [res["questions"][i]["check"]["span"][0] for i in range(5)]
    last_offset = parts[-1][0]
    assert any(s >= last_offset for s in starts), "no question came from the last chunk"
    assert any(s < last_offset for s in starts)


def test_spares_fill_gaps_when_a_chunk_comes_back_short(monkeypatch):
    notes = long_notes()
    last_offset = generate.chunks(notes)[-1][0]

    def first_chunk_only(system, user, model=None, temperature=0.4):
        text = user.split("<<<\n", 1)[1]
        if notes.index(text.split("\n", 1)[0]) >= last_offset:
            return {"questions": []}  # the last chunk gives nothing
        return fake_ai(system, user, model, temperature)

    monkeypatch.setattr(llm, "chat_json", first_chunk_only)
    res = generate.make_quiz(notes, n=5)
    assert len(res["questions"]) == 5  # spares and round 2 still fill the quiz


def test_duplicates_are_not_counted_as_checker_removals(monkeypatch):
    notes = long_notes()[:1500]

    def repeats(system, user, model=None, temperature=0.4):
        qs = fake_ai(system, user, model, temperature)["questions"]
        return {"questions": qs + qs[:1]}  # one exact repeat

    monkeypatch.setattr(llm, "chat_json", repeats)
    res = generate.make_quiz(notes, n=3)
    assert res["stats"]["duplicates"] >= 1
    assert res["stats"]["removed_by_checker"] == 0


class _Resp:
    def __init__(self, status, body=None, text=None):
        self.status_code, self._body, self._text = status, body, text

    def json(self):
        if self._text is not None:
            raise ValueError("not json")
        return self._body


@pytest.mark.parametrize("status", [400, 403, 500])
def test_ai_server_http_errors_become_service_down(monkeypatch, status):
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: _Resp(status, {}))
    with pytest.raises(llm.ServiceDown):
        llm.chat_json("s", "u")


@pytest.mark.parametrize("exc", [httpx.WriteTimeout("x"), httpx.PoolTimeout("x"), httpx.ReadError("x")])
def test_ai_server_transport_errors_become_service_down(monkeypatch, exc):
    def boom(*a, **k):
        raise exc

    monkeypatch.setattr(llm.httpx, "post", boom)
    with pytest.raises(llm.ServiceDown):
        llm.chat_json("s", "u")


def test_non_json_ai_reply_is_bad_output(monkeypatch):
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: _Resp(200, text="<html>"))
    with pytest.raises(llm.BadOutput):
        llm.chat_json("s", "u")


def test_api_returns_cleaned_notes_so_highlight_lines_up():
    sample = (Path(__file__).parent.parent / "samples").glob("*.txt")
    notes = next(iter(sorted(sample))).read_text()
    padded = "\n\n   \n" + notes
    r = TestClient(app).post("/api/quiz", json={"notes": padded, "n": 3, "basic": True})
    assert r.status_code == 200
    data = r.json()
    used = data["notes_used"]
    assert used == generate.validate_notes(padded)
    for q in data["questions"]:
        a, b = q["check"]["span"]
        assert used[a:b].strip()  # the span points at real text in the notes the page shows


def test_kept_rows_counts_marked_and_unmarked(tmp_path):
    sys.path.insert(0, str(Path(__file__).parent.parent / "eval"))
    import make_proof

    sheet = tmp_path / "HAND-CHECK.md"
    sheet.write_text("## A kept\n| 1 | s | q | a | y |\n| 2 | s | q | a |  |\n| 3 | s | q | a | n |\n## B removed\n| 1 | s | q | a | r | y |\n")
    assert make_proof.kept_rows(sheet) == 3
    h = make_proof.hand_check(sheet, tmp_path / "none.md")
    assert h["kept_marked"] == 2 and h["kept_right"] == 1
