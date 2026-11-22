"""Model comparison + checker evidence.

For each model and each sample note: ask for 5 questions with the checker OFF, then score every raw
question with the checker. Repeats each run so we can see if results are stable.
Output: eval/results/<stamp>.json (every question) and eval/results/<stamp>.md (summary table).

Usage: uv run python eval/run_eval.py [--models a,b] [--repeats 2] [--n 5]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from backend import generate, llm

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "eval" / "results"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="gemma4:e4b,qwen3:8b,llama3.2:latest")
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--n", type=int, default=5)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M")
    rows, everything = [], []
    for model in a.models.split(","):
        for sample in sorted((ROOT / "samples").glob("*.txt")):
            notes = sample.read_text()
            for rep in range(a.repeats):
                rec = {"model": model, "sample": sample.stem, "repeat": rep}
                try:
                    r = generate.make_quiz(notes, a.n, model=model, verify=False)
                    qs = r["questions"]
                    rec.update(
                        seconds=r["stats"]["seconds"],
                        generated=len(qs),
                        passed=sum(q["check"]["ok"] for q in qs),
                        fail_reasons=[x for q in qs for x in q["check"]["reasons"]],
                        questions=qs,
                    )
                except (llm.ServiceDown, llm.BadOutput) as e:
                    rec.update(error=str(e), generated=0, passed=0, seconds=None, fail_reasons=[], questions=[])
                print(json.dumps({k: v for k, v in rec.items() if k != "questions"}), flush=True)
                everything.append(rec)
    (OUT / f"{stamp}.json").write_text(json.dumps(everything, indent=1))

    lines = [f"# Eval {stamp}", "", "Checker OFF while generating; every raw question then scored by the checker.", "",
             "| Model | Runs | Questions | Passed checker | Pass rate | Median seconds per quiz | Errors |",
             "|---|---|---|---|---|---|---|"]
    for model in a.models.split(","):
        rs = [r for r in everything if r["model"] == model]
        g = sum(r["generated"] for r in rs)
        p = sum(r["passed"] for r in rs)
        secs = sorted(r["seconds"] for r in rs if r["seconds"] is not None)
        med = secs[len(secs) // 2] if secs else None
        errs = sum(1 for r in rs if "error" in r)
        lines.append(f"| {model} | {len(rs)} | {g} | {p} | {p / g:.0%} | {med} | {errs} |" if g else
                     f"| {model} | {len(rs)} | 0 | 0 | n/a | {med} | {errs} |")
    lines += ["", "Failure reasons (all models):", ""]
    from collections import Counter
    c = Counter(x.split(" (")[0] for r in everything for x in r["fail_reasons"])
    lines += [f"- {k}: {v}" for k, v in c.most_common()]
    (OUT / f"{stamp}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
