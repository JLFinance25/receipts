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

QUOTE_MIN_KEYWORDS = 3  # a quote with fewer key words matches almost anywhere, so it proves nothing
QUOTE_MAX_CHARS = 700   # the prompt asks for one or two sentences; a page-long "quote" proves nothing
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


# Short forms whose full stop does NOT end a sentence ("e.g.", "U.S.", "McCulloch v. Maryland", "10th Amend.").
ABBREV = set(
    "e.g i.e u.s u.k d.c a.m p.m vs v mr ms mrs dr st no amend sec art ch fig approx ca jr sr gov govt natl "
    "dept inc co p pp cf est jan feb mar apr jun jul aug sep sept oct nov dec".split()
)
_BULLET = re.compile(r"^(?:[\s\-*\u2022>=~+]+|#{2,}\s*|\d{1,2}[.)]\s+|[a-zA-Z][.)]\s+)+")


def _ends_sentence(line: str, i: int) -> bool:
    """Is the '.', '!' or '?' at line[i] the end of a sentence?"""
    nxt = line[i + 1 : i + 2]
    if nxt and not nxt.isspace() and nxt not in "\"')]\u201d\u2019":
        return False  # "109.5", "U.S", "e.g.,"
    if line[i + 1 :].lstrip("\"')]\u201d\u2019")[:1] in (":", ";", ","):
        return False  # "(NOT the same!!):"
    if line[i] != ".":
        return True
    m = re.search(r"([A-Za-z][A-Za-z.]*)$", line[:i])
    tok = m.group(1).lower() if m else ""
    if tok in ABBREV or (len(tok) == 1 and m and m.group(1).isupper()):
        return False  # "e.g.", "U.S.", "J. Smith"
    rest = line[i + 1 :].lstrip("\"')]\u201d\u2019 \t")
    return not (rest[:1].islower())  # "etc. and" keeps going


def split_sentences(notes: str) -> list[Sentence]:
    """Sentences (and bullet lines) with their character positions in the original notes.

    Every line break is a boundary. Bullet marks ("- ", "* ", "1) ") and "=== heading ===" fences are left out of
    the sentence, so notes[start:end] == text always holds."""
    out: list[Sentence] = []
    pos = 0
    for line in notes.split("\n"):
        base = pos
        pos += len(line) + 1
        m = _BULLET.match(line)
        lo = m.end() if m else 0
        hi = len(line.rstrip().rstrip("=~-_*").rstrip()) if re.search(r"[=~_*-]{3,}\s*$", line) else len(line.rstrip())
        seg_start = lo
        i = lo
        while i < hi:
            if line[i] in ".!?" and _ends_sentence(line, i):
                j = i + 1
                while j < hi and line[j] in ".!?\"')]\u201d\u2019":
                    j += 1
                if line[seg_start:j].strip():
                    out.append(Sentence(base + seg_start, base + j, line[seg_start:j]))
                while j < hi and line[j].isspace():
                    j += 1
                seg_start = i = j
            else:
                i += 1
        tail = line[seg_start:hi]
        if tail.strip():
            lead = len(tail) - len(tail.lstrip())
            out.append(Sentence(base + seg_start + lead, base + hi, tail.strip()))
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

    question = q.get("question")
    question = question.strip() if isinstance(question, str) else ""
    raw_options = q.get("options")
    options = [str(o).strip() for o in raw_options] if isinstance(raw_options, (list, tuple)) else []
    idx = q.get("answer_index")
    quote = q.get("source_quote")
    quote = quote.strip() if isinstance(quote, str) else ""

    # 1. shape
    if not question:
        reasons.append("empty question")
    if len(options) != 4:
        reasons.append(f"needs 4 options, got {len(options)}")
    if any(not o for o in options):
        reasons.append("empty option")
    if len({norm(o) for o in options}) != len(options):
        reasons.append("duplicate options")
    if not isinstance(idx, int) or isinstance(idx, bool) or not (0 <= idx < len(options)):
        reasons.append("answer index out of range")
        idx = None
    if reasons:
        return Check(False, reasons)

    answer = options[idx]

    # 2. the quote must really be in the notes
    if len(quote) > QUOTE_MAX_CHARS:
        return Check(False, [f"source quote too long ({len(quote)} characters; copy one or two sentences)"])
    span = find_exact(notes, quote)
    if not span and len(key_words(quote)) < QUOTE_MIN_KEYWORDS:
        return Check(False, ["source quote too short to check against the notes"])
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
            # 3b. no wrong option may fit the passage BETTER than the marked answer (catches swapped answer keys,
            # e.g. "retroactive" marked when the notes say "proactive"). Ties are allowed.
            pk = key_words(passage)
            for j, o in enumerate(options):
                ok_ = key_words(o)
                if j != idx and ok_ and len(ok_ & pk) / len(ok_) > ascore:
                    reasons.append(f"a different option fits the notes better than the marked answer ({o[:60]})")
                    break
    else:
        ascore = 1.0  # e.g. "True"; nothing to compare

    # 4. no give-aways: the question should not contain the full answer
    if ak and len(ak) >= 2 and ak <= key_words(question):
        reasons.append("question gives away the answer")

    return Check(not reasons, reasons, span if qscore >= QUOTE_MIN else None, qscore, ascore)
