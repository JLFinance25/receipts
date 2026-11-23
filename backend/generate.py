"""Notes -> checked quiz. The AI writes questions; verify.py throws out any it can't back up."""
from __future__ import annotations

import random
import time

from . import llm
from .verify import check_question, norm, split_sentences

MIN_CHARS = 300
MAX_CHARS = 60_000
CHUNK_CHARS = 5_000

SYSTEM = """You write multiple-choice practice questions for a student, using ONLY the student's notes.
Rules:
- Every question must be answerable from the notes alone. Do not use outside facts.
- "source_quote" must be copied word for word from the notes: one or two full sentences that contain the answer.
- Exactly 4 options. One correct option; three wrong but believable options of similar length.
- "answer_index" is the 0-based position of the correct option. Vary where the correct option appears.
- Do not put the answer inside the question.
- Do not write "NOT" or "EXCEPT" questions; the correct option must be stated in the quote.
- Plain text only: no LaTeX, no markdown, no $ signs. Write formulas the way the notes write them (e.g. H2O).
- "explanation": one short sentence saying why the answer is right, based on the quote.
- Test understanding of important ideas (causes, definitions, steps, comparisons), not trivia like page numbers.
Return JSON only."""


class NotesProblem(ValueError):
    """The notes can't be quizzed (too short, too long, not text)."""


def validate_notes(notes: str) -> str:
    notes = (notes or "").replace("\r\n", "\n").strip()
    if not notes:
        raise NotesProblem("Paste some notes first.")
    letters = sum(c.isalpha() for c in notes)
    if letters < 0.5 * len(notes.replace(" ", "").replace("\n", "")):
        raise NotesProblem("These notes look like mostly numbers or symbols, not readable text. Paste text notes.")
    if len(notes) < MIN_CHARS:
        raise NotesProblem(
            f"These notes are too short to make a fair quiz ({len(notes)} characters). Add at least {MIN_CHARS}."
        )
    if len(notes) > MAX_CHARS:
        raise NotesProblem(f"These notes are too long ({len(notes):,} characters). The limit is {MAX_CHARS:,}.")
    return notes


def chunks(notes: str) -> list[tuple[int, str]]:
    """Split long notes on paragraph breaks into ~CHUNK_CHARS pieces so questions cover the whole document."""
    if len(notes) <= CHUNK_CHARS:
        return [(0, notes)]
    out, start, cur = [], 0, 0
    paras = notes.split("\n")
    pos = 0
    for p in paras:
        end = pos + len(p) + 1
        if end - start > CHUNK_CHARS and cur > start:
            out.append((start, notes[start:cur]))
            start = cur
        cur = end
        pos = end
    out.append((start, notes[start:]))
    return out


def _ask(text: str, n: int, model: str | None, avoid: list[str], seed: int) -> list[dict]:
    user = f"Write {n} questions from these notes.\n"
    if avoid:
        user += "Do not reuse these questions:\n" + "\n".join(f"- {a}" for a in avoid[:20]) + "\n"
    user += f"\nNOTES:\n<<<\n{text}\n>>>"
    try:
        data = llm.chat_json(SYSTEM, user, model=model, temperature=0.4 + 0.1 * seed)
    except llm.BadOutput:
        # one automatic retry with a cooler temperature
        data = llm.chat_json(SYSTEM, user, model=model, temperature=0.2)
    return [q for q in data["questions"] if isinstance(q, dict)]


def make_quiz(notes: str, n: int = 5, model: str | None = None, verify: bool = True) -> dict:
    """Returns {questions, dropped, stats}. Raises NotesProblem or llm.ServiceDown."""
    notes = validate_notes(notes)
    n = max(1, min(int(n), 15))
    t0 = time.time()
    sents = split_sentences(notes)
    parts = chunks(notes)
    kept: list[dict] = []
    dropped: list[dict] = []
    seen: set[str] = set()
    raw_total = 0

    for rnd in range(2):  # round 2 only runs if the checker threw too many out
        need = n - len(kept)
        if need <= 0:
            break
        # spread the questions over the chunks of the notes
        per = [need // len(parts) + (1 if i < need % len(parts) else 0) for i in range(len(parts))]
        for (offset, text), k in zip(parts, per):
            if k == 0:
                continue
            ask_for = k + (1 if verify else 0)  # ask for a spare in case one fails the check
            for q in _ask(text, ask_for, model, [x["question"] for x in kept], rnd):
                raw_total += 1
                key = norm(str(q.get("question", "")))
                if key in seen:
                    dropped.append({"question": q.get("question", ""), "reasons": ["duplicate question"]})
                    continue
                seen.add(key)
                c = check_question(q, notes, sents)
                q["check"] = {
                    "ok": c.ok,
                    "reasons": c.reasons,
                    "span": list(c.span) if c.span else None,
                    "quote_match": round(c.quote_score, 3),
                    "answer_match": round(c.answer_score, 3),
                }
                if c.ok or not verify:
                    kept.append(q)
                else:
                    dropped.append({"question": q.get("question", ""), "reasons": c.reasons})
        kept = kept[:n] if not verify else kept
        if not verify:
            break

    kept = kept[:n]
    # shuffle option order so the correct answer isn't always in the same slot (fixes a known small-model habit)
    rng = random.Random(len(notes))
    for q in kept:
        if q["check"]["ok"] and isinstance(q.get("answer_index"), int) and len(q.get("options", [])) == 4:
            correct = q["options"][q["answer_index"]]
            opts = q["options"][:]
            rng.shuffle(opts)
            q["options"], q["answer_index"] = opts, opts.index(correct)

    return {
        "questions": kept,
        "dropped": dropped,
        "stats": {
            "asked": n,
            "returned": len(kept),
            "generated": raw_total,
            "removed_by_checker": len(dropped),
            "seconds": round(time.time() - t0, 1),
            "model": model or llm.DEFAULT_MODEL,
            "chunks": len(parts),
            "verified": verify,
        },
    }
