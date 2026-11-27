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
    notes = str(notes or "").replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "").strip()
    if not notes:
        raise NotesProblem("Paste some notes first.")
    letters = sum(c.isalpha() for c in notes)
    if letters < 0.5 * sum(not c.isspace() for c in notes):
        raise NotesProblem("These notes look like mostly numbers or symbols, not readable text. Paste text notes.")
    if len(notes) < MIN_CHARS:
        raise NotesProblem(
            f"These notes are too short to make a fair quiz ({len(notes)} characters). Add at least {MIN_CHARS}."
        )
    if len(notes) > MAX_CHARS:
        raise NotesProblem(f"These notes are too long ({len(notes):,} characters). The limit is {MAX_CHARS:,}.")
    return notes


def chunks(notes: str) -> list[tuple[int, str]]:
    """Split long notes on line breaks into ~CHUNK_CHARS pieces so questions cover the whole document.
    A single huge line (a pasted wall of text) is cut at sentence ends or spaces. Pieces are back to back, so
    joined together they give the notes again."""
    if len(notes) <= CHUNK_CHARS:
        return [(0, notes)]
    cuts: list[int] = []  # places where a piece may end
    pos = 0
    for line in notes.split("\n"):
        line_end = pos + len(line) + 1
        if len(line) > CHUNK_CHARS:
            i = pos
            while line_end - i > CHUNK_CHARS:
                window = notes[i : i + CHUNK_CHARS]
                k = max(window.rfind(". "), window.rfind("? "), window.rfind("! "))
                k = k + 2 if k > CHUNK_CHARS // 2 else (window.rfind(" ") + 1 or CHUNK_CHARS)
                i += k
                cuts.append(i)
        cuts.append(min(line_end, len(notes)))
        pos = line_end
    out, start, prev = [], 0, 0
    for c in cuts:
        if c - start > CHUNK_CHARS and prev > start:
            out.append((start, notes[start:prev]))
            start = prev
        prev = c
    out.append((start, notes[start:]))
    out = [(o, t) for o, t in out if t.strip()]
    if len(out) > 1 and len(out[-1][1]) < 500:  # a tiny last piece is not worth its own questions
        out[-2:] = [(out[-2][0], notes[out[-2][0]:])]
    return out or [(0, notes)]


def _clean(q: dict) -> bool:
    """Make every text field a string (small models sometimes send a number). False = shape too broken to use."""
    def text(v):
        return str(v) if isinstance(v, (str, int, float)) and not isinstance(v, bool) else None
    for key in ("question", "source_quote", "explanation"):
        if key in q:
            if text(q[key]) is None:
                return False
            q[key] = text(q[key])
    if isinstance(q.get("options"), list):
        opts = [text(o) for o in q["options"]]
        if any(o is None for o in opts):
            return False
        q["options"] = opts
    return True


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
    out = []
    for q in data["questions"]:
        if not isinstance(q, dict) or not _clean(q):
            continue
        opts, idx = q.get("options"), q.get("answer_index")
        # small models sometimes add a 5th option; keep the marked one plus the first 3 others
        if isinstance(opts, list) and len(opts) > 4 and isinstance(idx, int) and not isinstance(idx, bool) and 0 <= idx < len(opts):
            others = [o for i, o in enumerate(opts) if i != idx][:3]
            q["options"] = others[:idx] + [opts[idx]] + others[idx:] if idx <= 3 else others + [opts[idx]]
            q["answer_index"] = min(idx, 3)
        out.append(q)
    return out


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
    spares: list[dict] = []  # passing questions beyond a chunk's share; used only to fill gaps
    raw_total = 0

    for rnd in range(2):  # round 2 only runs if the checker threw too many out
        need = n - len(kept)
        if need > 0 and spares:  # fill gaps from spares first, before asking the AI again
            kept.extend(spares[:need])
            del spares[:need]
            need = n - len(kept)
        if need <= 0:
            break
        # spread the questions over the chunks of the notes
        per = [need // len(parts) + (1 if i < need % len(parts) else 0) for i in range(len(parts))]
        for (offset, text), k in zip(parts, per):
            if k == 0:
                continue
            ask_for = k + (1 if verify else 0)  # ask for a spare in case one fails the check
            chunk_kept = 0  # keep at most k from each chunk, so early chunks can't fill the whole quiz
            for q in _ask(text, ask_for, model, [x["question"] for x in kept + spares], rnd):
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
                    if chunk_kept < k:
                        kept.append(q)
                        chunk_kept += 1
                    else:
                        spares.append(q)
                else:
                    dropped.append({"question": q.get("question", ""), "reasons": c.reasons})
        kept = kept[:n] if not verify else kept
        if not verify:
            break

    if len(kept) < n and spares:
        kept.extend(spares[: n - len(kept)])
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
            "removed_by_checker": sum(1 for d in dropped if d["reasons"] != ["duplicate question"]),
            "duplicates": sum(1 for d in dropped if d["reasons"] == ["duplicate question"]),
            "seconds": round(time.time() - t0, 1),
            "model": model or llm.DEFAULT_MODEL,
            "chunks": len(parts),
            "verified": verify,
        },
    }
