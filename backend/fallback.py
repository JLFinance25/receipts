"""Backup quiz with NO AI, used when the AI server is down.

Fill-in-the-blank: hide one important word in a sentence from the notes; the wrong options are other
important words from the notes. Simpler questions, but they always come straight from the notes.
"""
from __future__ import annotations

import random
import re
from collections import Counter

from .verify import STOP, split_sentences


def make_basic_quiz(notes: str, n: int = 5) -> dict:
    sents = [s for s in split_sentences(notes) if 8 <= len(s.text.split()) <= 40]
    vocab = Counter(w for w in re.findall(r"[A-Za-z][A-Za-z-]{4,}", notes) if w.lower() not in STOP)
    pool = [w for w, _ in vocab.most_common(60)]
    rng = random.Random(len(notes))
    rng.shuffle(sents)
    out, used = [], set()
    for s in sents:
        cands = [w for w in re.findall(r"[A-Za-z][A-Za-z-]{4,}", s.text) if w in pool and w.lower() not in used]
        if not cands:
            continue
        target = max(cands, key=len)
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
        "stats": {"asked": n, "returned": len(out), "model": "none (basic backup quiz)", "verified": True},
    }
