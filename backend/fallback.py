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
    "which while whole would years".split()
)


def make_basic_quiz(notes: str, n: int = 5) -> dict:
    sents = [s for s in split_sentences(notes) if 8 <= len(s.text.split()) <= 40]
    # Key terms = words the notes repeat (2+ times) or names written with a capital mid-sentence.
    # This skips one-off verbs like "describes" that make useless blanks.
    vocab = Counter(w.lower() for w in re.findall(r"[A-Za-z][A-Za-z-]{4,}", notes) if w.lower() not in STOP and w.lower() not in GENERIC)
    caps = {m.group(1) for m in re.finditer(r"(?<=[a-z,] )([A-Z][a-z]{4,})", notes)}
    top = {w for w, c in vocab.items() if c >= 2} | {c.lower() for c in caps if c.lower() not in GENERIC}
    rng = random.Random(len(notes))
    rng.shuffle(sents)
    out, used = [], set()
    surface = {}
    for w in re.findall(r"[A-Za-z][A-Za-z-]{4,}", notes):
        surface.setdefault(w.lower(), w)
    pool = sorted(top, key=lambda w: -vocab[w])
    pool = [surface.get(w, w) for w in pool]
    for s in sents:
        cands = [w for w in re.findall(r"[A-Za-z][A-Za-z-]{4,}", s.text) if w.lower() in top and w.lower() not in used]
        if not cands:
            continue
        # the most specific key term in the sentence (least common in the notes), longer on ties
        target = min(cands, key=lambda w: (vocab[w.lower()], -len(w)))
        wrong = [w for w in pool if w.lower() != target.lower() and w not in s.text]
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
    return {
        "questions": out,
        "dropped": [],
        "stats": {"asked": n, "returned": len(out), "model": "none (basic backup quiz)", "verified": True, "basic": True},
    }
