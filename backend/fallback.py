"""Backup quiz with NO AI, used when the AI server is down.

Fill-in-the-blank: hide one important word in a sentence from the notes; the wrong options are other
important words from the notes. Simpler questions, but they always come straight from the notes.
"""
from __future__ import annotations

import random
import re
from collections import Counter

from .verify import STOP, split_sentences

# everyday words that make useless blanks
GENERIC = set(
    "about above after again along also among another around because before below between called close could "
    "during every first found going great large later least makes mostly often other people place really since "
    "small something start still their there these thing things those three through under until using where "
    "which while whole would years being become becomes became happens happen happened matters against notes note "
    "takes gives shows means makes keeps comes goes needs wants gets puts uses used does done like likely "
    "unverified causes minus basically probably maybe roughly sorry typed class test exam essay review study".split()
)


def _is_heading(text: str) -> bool:
    """Titles, ALL-CAPS headings, '=== x ===' fences and 'to do' lines make poor questions."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return True
    if sum(c.isupper() for c in letters) / len(letters) > 0.6:
        return True
    return bool(re.search(r"={2,}|\bTODO\b|\(test \w+!*\)|:\s*$", text))


def _style(w: str) -> str:
    return "upper" if w.isupper() and len(w) > 1 else "title" if w[:1].isupper() else "lower"


def make_basic_quiz(notes: str, n: int = 5) -> dict:
    n = max(1, min(int(n), 15))
    sents = [s for s in split_sentences(notes) if 8 <= len(s.text.split()) <= 40 and not _is_heading(s.text)]
    # Key terms = words the notes repeat (2+ times) or names written with a capital mid-sentence.
    # This skips one-off verbs like "describes" that make useless blanks.
    vocab = Counter(w.lower() for w in re.findall(r"[A-Za-z][A-Za-z-]{4,}", notes) if w.lower() not in STOP and w.lower() not in GENERIC)
    caps = {m.group(1) for m in re.finditer(r"(?<=[a-z,] )([A-Z][a-z]{4,})", notes)}
    top = {w for w, c in vocab.items() if c >= 2} | {c.lower() for c in caps if c.lower() not in GENERIC}
    rng = random.Random(len(notes))
    rng.shuffle(sents)
    out, used = [], set()
    # the spelling to show for each key term: its most common form, but never SHOUTING if a normal form exists
    forms: dict[str, Counter] = {}
    for w in re.findall(r"[A-Za-z][A-Za-z-]{4,}", notes):
        forms.setdefault(w.lower(), Counter())[w] += 1
    surface = {k: min(c, key=lambda f: (f.isupper(), -c[f])) for k, c in forms.items()}
    pool = sorted(top, key=lambda w: -vocab[w])
    pool = [surface.get(w, w) for w in pool]
    for s in sents:
        low = s.text.lower()
        cands = [
            w for w in re.findall(r"[A-Za-z][A-Za-z-]{4,}", s.text)
            if w.lower() in top and w.lower() not in used
            and len(re.findall(rf"\b{re.escape(w.lower())}\b", low)) == 1  # a repeated word would give the answer away
        ]
        if not cands:
            continue
        # the most specific key term in the sentence (least common in the notes), longer on ties;
        # a word that opens the sentence leaves no clue, so it goes last
        target = min(cands, key=lambda w: (s.text.startswith(w), vocab[w.lower()], -len(w)))
        wrong = [w for w in pool if w.lower() != target.lower() and w.lower() not in low and w.lower()[:5] != target.lower()[:5]]
        same = [w for w in wrong if _style(w) == _style(target)]
        wrong = same + [w for w in wrong if w not in same] if len(same) >= 3 else wrong
        if len(wrong) < 3:
            continue
        opts = rng.sample(wrong[:20], 3) + [target]
        rng.shuffle(opts)
        blanked = re.sub(rf"\b{re.escape(target)}\b", "_____", s.text, count=1)
        out.append(
            {
                "question": f"Fill in the blank: {blanked}",
                "options": opts,
                "answer_index": opts.index(target),
                "source_quote": s.text,
                "explanation": "This sentence is copied from your notes.",
                "check": {"ok": True, "reasons": [], "span": [s.start, s.end], "quote_match": 1.0, "answer_match": 1.0},
            }
        )
        used.add(target.lower())
        if len(out) >= n:
            break
    stats_note = {} if out else {"note": "These notes do not have enough repeated key terms for a basic quiz. Add more detail."}
    return {
        "questions": out,
        "dropped": [],
        "stats": {"asked": n, "returned": len(out), "model": "none (basic backup quiz)", "verified": True, "basic": True, **stats_note},
    }
