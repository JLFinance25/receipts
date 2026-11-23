"""Make HAND-CHECK.md: 20 questions (5 per sample note) for a person to mark right/wrong against the notes.

Takes checker-PASSED questions from the newest eval results for one model, plus every checker-FAILED one
(so the person can also say whether the checker was right to remove it).
Usage: uv run python eval/make_handcheck.py [--model gemma4:e4b]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.verify import check_question  # noqa: E402

ROOT = Path(__file__).resolve().parent


def cell(s: str) -> str:
    return str(s).replace("|", "/").replace("\n", " ")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gemma4:e4b")
    a = ap.parse_args()
    samples = ROOT.parent / "samples"

    def rescore(r):  # use the CURRENT checker, not the verdict stored at eval time
        text = (samples / f"{r['sample']}.txt").read_text()
        for q in r["questions"]:
            c = check_question(q, text)
            q["check"] = {"ok": c.ok, "reasons": c.reasons}
        return r

    latest = sorted((ROOT / "results").glob("*.json"))[-1]
    runs = [rescore(r) for r in json.loads(latest.read_text()) if r["model"] == a.model]
    passed, failed = [], []
    for r in runs:
        for q in r["questions"]:
            if q["check"]["ok"]:
                passed.append((r["sample"], q))
    # part B: every question the checker removed, across ALL eval runs for this model (more evidence)
    for f in sorted((ROOT / "results").glob("*.json")):
        for r in json.loads(f.read_text()):
            if r["model"] == a.model:
                rescore(r)
                failed += [(r["sample"], q) for q in r["questions"] if not q["check"]["ok"]
                           and not all(x.startswith(("needs 4 options", "duplicate options", "empty question", "answer index"))
                                       for x in q["check"]["reasons"])]  # format-only removals are obvious, skip
    pick, per = [], {}
    for s, q in passed:
        if per.get(s, 0) < 3:  # 3 per note keeps the sheet to ~25 min
            pick.append((s, q))
            per[s] = per.get(s, 0) + 1
    L = [f"# Hand-check (source: eval/results/{latest.name}, model {a.model})", "",
         "For each row: open the sample note in `samples/`, check the question against the notes.",
         "Mark **Right?** Y if the marked answer is correct according to the notes AND only one option is correct. "
         "Mark **Useful?** Y if it tests something worth knowing for a test.", "",
         "## A. Questions that PASSED the checker (what students would see)", "",
         "| # | Note | Question | Marked answer | Right? | Useful? | Comment |", "|---|---|---|---|---|---|---|"]
    for i, (s, q) in enumerate(pick, 1):
        L.append(f"| {i} | {s} | {cell(q['question'])} | {cell(q['options'][q['answer_index']])} |  |  |  |")
    L += ["", "## B. Questions the checker REMOVED, from all eval runs (was the checker right?)", "",
          "| # | Note | Question | Marked answer | Checker's reason | Checker right to remove? | Comment |",
          "|---|---|---|---|---|---|---|"]
    for i, (s, q) in enumerate(failed, 1):
        ans = q["options"][q["answer_index"]] if isinstance(q.get("answer_index"), int) and 0 <= q["answer_index"] < len(q.get("options", [])) else "?"
        L.append(f"| {i} | {s} | {cell(q.get('question',''))} | {cell(ans)} | {cell('; '.join(q['check']['reasons']))} |  |  |")
    L += ["", "Checked by: ______  Date: ______"]
    (ROOT / "HAND-CHECK.md").write_text("\n".join(L) + "\n")
    print(f"wrote eval/HAND-CHECK.md: {len(pick)} passed, {len(failed)} removed")


if __name__ == "__main__":
    main()
