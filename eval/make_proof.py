"""Build frontend/proof.json for the "How we test it" page, only from files on disk:
eval/results/*.json (model runs), eval/HAND-CHECK.md (person's marks) and eval/planted.json (planted-error test).
Usage: uv run python eval/make_proof.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.verify import check_question  # noqa: E402

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "frontend" / "proof.json"
SAMPLES = ROOT.parent / "samples"
MODEL = "gemma4:e4b"
FORMAT = ("needs 4 options", "duplicate options", "empty question", "answer index")


def median(xs):
    xs = sorted(x for x in xs if x is not None)
    return xs[len(xs) // 2] if xs else None


def hand_check():
    """Count the person's marks in HAND-CHECK.md. Blank cells = not checked yet."""
    p = ROOT / "HAND-CHECK.md"
    if not p.exists():
        return None
    a_right = a_marked = b_right = b_marked = 0
    verdicts = {}  # removed question text -> "y"/"n" (was the checker right to remove it?)
    part = None
    for line in p.read_text().splitlines():
        if line.startswith("## A"):
            part = "A"
        elif line.startswith("## B"):
            part = "B"
        elif part and re.match(r"\|\s*\d+\s*\|", line):
            cells = [c.strip().lower() for c in line.strip("|").split("|")]
            mark = cells[4] if part == "A" else cells[5]
            if mark[:1] in ("y", "n"):
                if part == "A":
                    a_marked += 1
                    a_right += mark.startswith("y")
                else:
                    verdicts[cells[2]] = mark[:1]
                    b_marked += 1
                    b_right += mark.startswith("y")
    return {"verdicts": verdicts, "kept_marked": a_marked, "kept_right": a_right, "removed_marked": b_marked, "removed_right": b_right}


def main():
    runs = []
    for f in sorted((ROOT / "results").glob("*.json")):
        for r in json.loads(f.read_text()):
            r["file"] = f.stem
            # re-score every stored raw question with the CURRENT checker, so the page matches today's code
            sp = SAMPLES / f"{r['sample']}.txt"
            if sp.exists():
                text = sp.read_text()
                for q in r["questions"]:
                    c = check_question(q, text)
                    q["check"] = {"ok": c.ok, "reasons": c.reasons, "span": list(c.span) if c.span else None}
                r["passed"] = sum(q["check"]["ok"] for q in r["questions"])
            runs.append(r)

    # model comparison: the run file that tested more than one model
    multi = {}
    for r in runs:
        multi.setdefault(r["file"], set()).add(r["model"])
    cmp_file = max(multi, key=lambda k: (len(multi[k]), k))
    models = []
    for m in sorted({r["model"] for r in runs if r["file"] == cmp_file}):
        rs = [r for r in runs if r["file"] == cmp_file and r["model"] == m]
        g = sum(r["generated"] for r in rs)
        p = sum(r["passed"] for r in rs)
        models.append({"model": m, "questions": g, "passed": p, "seconds": median(r["seconds"] for r in rs),
                       "chosen": m == MODEL})

    # every raw question the chosen model wrote, across all runs
    g_runs = [r for r in runs if r["model"] == MODEL]
    total = sum(r["generated"] for r in g_runs)
    passed = sum(r["passed"] for r in g_runs)
    caught, fmt = [], 0
    for r in g_runs:
        notes = (SAMPLES / f"{r['sample']}.txt").read_text() if (SAMPLES / f"{r['sample']}.txt").exists() else ""
        for q in r["questions"]:
            if q["check"]["ok"]:
                continue
            if all(x.startswith(FORMAT) for x in q["check"]["reasons"]):
                fmt += 1  # broken shape (e.g. 5 options), not a content error: counted, not shown as a card
                continue
            ai = q["options"][q["answer_index"]] if isinstance(q.get("answer_index"), int) and 0 <= q["answer_index"] < len(q.get("options", [])) else "?"
            span = q["check"].get("span")
            caught.append({
                "note": r["sample"], "run": r["file"], "question": q.get("question", ""), "ai_answer": ai,
                "quote": q.get("source_quote", ""),
                "notes_say": notes[span[0]:span[1]] if span and notes else "",
                "reason": "; ".join(q["check"]["reasons"]),
            })

    planted = None
    pp = ROOT / "planted.json"
    if pp.exists():
        planted = json.loads(pp.read_text()).get("summary")

    hc = hand_check()
    for c in caught:
        v = (hc or {}).get("verdicts", {}).get(c["question"].strip().lower().replace("|", "/"))
        c["person"] = {"y": "right to remove", "n": "wrong to remove"}.get(v, "not checked yet")
    out = {
        "model": MODEL,
        "comparison_run": cmp_file,
        "models": models,
        "raw": {"runs": len(g_runs), "questions": total, "passed": passed, "removed": total - passed, "format_removed": fmt,
                "files": sorted({r["file"] for r in g_runs})},
        "caught": caught,
        "hand_check": hc,
        "planted": planted,
    }
    OUT.write_text(json.dumps(out, indent=1))
    print(f"wrote {OUT.relative_to(ROOT.parent)}: {total} questions, {len(caught)} caught, planted={planted is not None}")


if __name__ == "__main__":
    main()
