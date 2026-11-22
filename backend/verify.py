"""Grounding checker: is each AI-written question really backed by the student's notes?

No AI here on purpose. These are plain, repeatable string checks, so the checker
cannot "hallucinate" the same way the question writer can.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

STOP = set(
    "a an the of to in on at for by with from and or but is are was were be been being as that this these those "
    "it its into than then so such which who whom what when where why how not no do does did can could will would "
    "should may might has have had there their they them he she his her we our you your i".split()
)

QUOTE_MIN = 0.80   # share of the quote's key words that must appear in one passage of the notes
ANSWER_MIN = 0.50  # share of the correct answer's key words that must appear in that passage


def norm(s: str) -> str:
    s = s.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", s).strip()


def words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", norm(s))


def key_words(s: str) -> set[str]:
    return {w for w in words(s) if w not in STOP and (len(w) > 2 or w.isdigit())}


@dataclass
class Sentence:
    start: int
    end: int
    text: str


def split_sentences(notes: str) -> list[Sentence]:
    """Sentences (and bullet lines) with their character positions in the original notes."""
    out: list[Sentence] = []
    for m in re.finditer(r"[^\n.!?]+(?:[.!?]+|$)", notes, flags=re.M):
        txt = m.group(0)
        if txt.strip():
            lead = len(txt) - len(txt.lstrip())
            out.append(Sentence(m.start() + lead, m.end(), txt.strip()))
    return out


@dataclass
class Check:
    ok: bool
    reasons: list[str] = field(default_factory=list)
    span: tuple[int, int] | None = None  # where the supporting passage is in the notes
    quote_score: float = 0.0
    answer_score: float = 0.0


def find_exact(notes: str, quote: str) -> tuple[int, int] | None:
    ws = words(quote)
    if len(ws) < 3:
        return None
    pat = r"\W+".join(re.escape(w) for w in ws)
    m = re.search(pat, notes, flags=re.I)
    return (m.start(), m.end()) if m else None


def best_passage(notes: str, sents: list[Sentence], quote: str) -> tuple[float, tuple[int, int] | None, str]:
    """Best window of 1-3 consecutive sentences, scored by how many of the quote's key words it contains."""
    qk = key_words(quote)
    if not qk:
        return 0.0, None, ""
    best = (0.0, None, "")
    for i in range(len(sents)):
        for j in range(i, min(i + 3, len(sents))):
            win = notes[sents[i].start : sents[j].end]
            score = len(qk & key_words(win)) / len(qk)
            # prefer shorter windows on ties
            if score > best[0] + 1e-9:
                best = (score, (sents[i].start, sents[j].end), win)
    return best


def check_question(q: dict, notes: str, sents: list[Sentence] | None = None) -> Check:
    sents = sents if sents is not None else split_sentences(notes)
    reasons: list[str] = []

    question = str(q.get("question", "")).strip()
    options = [str(o).strip() for o in q.get("options", [])]
    idx = q.get("answer_index")
    quote = str(q.get("source_quote", "")).strip()

    # 1. shape
    if not question:
        reasons.append("empty question")
    if len(options) != 4:
        reasons.append(f"needs 4 options, got {len(options)}")
    if len({norm(o) for o in options}) != len(options):
        reasons.append("duplicate options")
    if not isinstance(idx, int) or not (0 <= idx < len(options)):
        reasons.append("answer index out of range")
        idx = None
    if reasons:
        return Check(False, reasons)

    answer = options[idx]

    # 2. the quote must really be in the notes
    span = find_exact(notes, quote)
    if span:
        qscore, passage = 1.0, notes[span[0] : span[1]]
        # widen the passage to whole sentences for the answer check and highlight
        for s in sents:
            if s.start <= span[0] < s.end or s.start < span[1] <= s.end:
                span = (min(span[0], s.start), max(span[1], s.end))
        passage = notes[span[0] : span[1]]
    else:
        qscore, span, passage = best_passage(notes, sents, quote)
    if qscore < QUOTE_MIN:
        reasons.append(f"source quote not found in notes (match {qscore:.0%})")

    # 3. the correct answer must be supported by that passage
    ak = key_words(answer)
    if ak:
        ascore = len(ak & key_words(passage)) / len(ak)
        if ascore < ANSWER_MIN:
            reasons.append(f"correct answer not supported by the quoted passage (match {ascore:.0%})")
    else:
        ascore = 1.0  # e.g. "True"; nothing to compare

    # 4. no give-aways: the question should not contain the full answer
    if ak and len(ak) >= 2 and ak <= key_words(question):
        reasons.append("question gives away the answer")

    return Check(not reasons, reasons, span if qscore >= QUOTE_MIN else None, qscore, ascore)
