"""Regression tests for bugs found in the Codex review (Nov 27)."""
from pathlib import Path

import pytest

from backend import generate, llm

FRONT = Path(__file__).resolve().parent.parent / "frontend"


@pytest.mark.parametrize("content", [None, 5, ["x"]])
def test_non_text_model_reply_is_bad_output(monkeypatch, content):
    class Reply:
        status_code = 200

        def json(self):
            return {"message": {"content": content}}

    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: Reply())
    with pytest.raises(llm.BadOutput):
        llm.chat_json("s", "u")


def test_numbers_become_text_and_broken_shapes_are_skipped(monkeypatch):
    good = {"question": "Q?", "options": ["a", 123, "c", "d"], "answer_index": 0, "source_quote": "q", "explanation": "e"}
    bad = {"question": {"x": 1}, "options": ["a", "b", "c", "d"], "answer_index": 0}
    nested = {"question": "Q2?", "options": ["a", None, "c", "d"], "answer_index": 0}
    monkeypatch.setattr(llm, "chat_json", lambda *a, **k: {"questions": [good, bad, nested]})
    out = generate._ask("notes", 3, None, [], 0)
    assert [q["question"] for q in out] == ["Q?"]
    assert out[0]["options"] == ["a", "123", "c", "d"]


def test_highlight_slices_by_whole_characters():
    js = (FRONT / "app.js").read_text()
    assert "Array.from(t).slice(a, b)" in js
    assert "notesAtQuiz.slice(" not in js


def test_proof_card_never_shows_ai_quote_as_notes():
    assert "c.notes_say || c.quote" not in (FRONT / "proof.js").read_text()
