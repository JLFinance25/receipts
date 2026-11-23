"""Planted-error test: no AI model needed.

Takes real questions the AI wrote that PASSED the checker (from eval/results), breaks each one on purpose,
and counts how often the checker catches the break:
  wrong_key     - the marked answer is moved to a wrong option (the classic AI quiz mistake)
  fake_quote    - the quote is swapped for a sentence from a DIFFERENT note (a made-up source)
  edited_quote  - two content words in the quote are replaced, so the "quote" is not really in the notes
Writes eval/planted.json (every case) and prints a summary table.
Usage: PYTHONPATH=. uv run python eval/planted.py
"""
from __future__ import annotations

import copy
import json
import random
from pathlib import Path

from backend.verify import check_question, key_words, split_sentences

ROOT = Path(__file__).resolve().parent
SAMPLES = ROOT.parent / "samples"
MODEL = "gemma4:e4b"
SWAP = ["water", "energy", "president", "memory", "carbon", "treaty", "oxygen", "congress", "neuron", "salt"]


def main():
    rng = random.Random(7)
    notes = {p.stem: p.read_text() for p in SAMPLES.glob("*.txt")}
    seen, base = set(), []
    for f in sorted((ROOT / "results").glob("*.json")):
        for r in json.loads(f.read_text()):
            if r["model"] != MODEL or r["sample"] not in notes:
                continue
            for q in r["questions"]:
                k = q.get("question", "")
                if k not in seen and check_question(q, notes[r["sample"]]).ok:  # passes the CURRENT checker
                    seen.add(k)
                    base.append((r["sample"], q))
    cases = []
    for sample, q in base:
        text, sents = notes[sample], split_sentences(notes[sample])
        # 1. wrong key
        for wrong in [i for i in range(len(q["options"])) if i != q["answer_index"]][:1]:
            b = copy.deepcopy(q)
            b["answer_index"] = wrong
            cases.append(("wrong_key", sample, b, text, sents))
        # 2. quote from another note
        other = rng.choice([s for s in notes if s != sample])
        osents = [s.text for s in split_sentences(notes[other]) if len(s.text.split()) > 6]
        if osents:
            b = copy.deepcopy(q)
            b["source_quote"] = rng.choice(osents)
            cases.append(("fake_quote", sample, b, text, sents))
        # 3. two content words replaced inside the quote
        words = q["source_quote"].split()
        idx = [i for i, w in enumerate(words) if w.lower().strip(".,;:()") in key_words(q["source_quote"])]
        if len(idx) >= 2:
            b = copy.deepcopy(q)
            for i in rng.sample(idx, 2):
                words[i] = rng.choice(SWAP)
            b["source_quote"] = " ".join(words)
            cases.append(("edited_quote", sample, b, text, sents))

    out, summary = [], {}
    for kind, sample, q, text, sents in cases:
        c = check_question(q, text, sents)
        caught = not c.ok
        s = summary.setdefault(kind, {"cases": 0, "caught": 0})
        s["cases"] += 1
        s["caught"] += caught
        out.append({"kind": kind, "note": sample, "question": q["question"], "marked": q["options"][q["answer_index"]],
                    "quote": q["source_quote"], "caught": caught, "reasons": c.reasons})
    (ROOT / "planted.json").write_text(json.dumps({"base_questions": len(base), "summary": summary, "cases": out}, indent=1))
    print(f"{len(base)} real questions that passed, broken on purpose:")
    for k, s in summary.items():
        print(f"  {k:13s} caught {s['caught']}/{s['cases']} ({100 * s['caught'] // max(1, s['cases'])}%)")


if __name__ == "__main__":
    main()
