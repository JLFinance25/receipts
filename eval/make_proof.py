"""Build frontend/proof.json for the "How we test it" page, only from files on disk:
eval/results/*.json (model runs), eval/HAND-CHECK.md and eval/HAND-CHECK-PART-C-2026-11-25.md
(person's marks), and eval/planted.json (planted-error test).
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


def kept_rows(path=ROOT / "HAND-CHECK.md"):
    """Number of kept-question rows in part A of the sheet, marked or not (so the page can say "3 of 24")."""
    path = Path(path)
    if not path.exists():
        return 0
    part, n = None, 0
    for line in path.read_text().splitlines():
        if line.startswith(("## A", "## B")):
            part = line[3]
        elif part == "A" and re.match(r"\|\s*\d+\s*\|", line):
            n += 1
    return n


def hand_check(path=ROOT / "HAND-CHECK.md", part_c_path=ROOT / "HAND-CHECK-PART-C-2026-11-25.md"):
    """Count the person's marks in the hand-check sheets. Blank cells = not checked yet."""
    path = Path(path)
    if not path.exists():
        return None
    marked = dict.fromkeys("ABC", 0)
    right = dict.fromkeys("ABC", 0)
    verdicts = {}  # removed question text -> "y"/"n" (was the checker right to remove it?)
    for sheet, headings, row in (
        (path, ("## A", "## B"), r"\|\s*\d+\s*\|"),
        (Path(part_c_path), ("## C",), r"\|\s*C\d+\s*\|"),
    ):
        if not sheet.exists():
            continue
        part = None
        for line in sheet.read_text().splitlines():
            if line.startswith(headings):
                part = line[3]
            elif part and re.match(row, line):
                cells = [c.strip().lower() for c in line.strip("|").split("|")]
                mark = cells[4 if part == "A" else 5][:1]
                if mark in ("y", "n"):
                    marked[part] += 1
                    right[part] += mark == "y"
                    if part != "A":
                        verdicts[cells[2]] = mark
    return {"verdicts": verdicts, "kept_marked": marked["A"], "kept_right": right["A"],
            "removed_marked": marked["B"] + marked["C"], "removed_right": right["B"] + right["C"],
            "removed_marked_c": marked["C"], "removed_right_c": right["C"]}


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

    # model comparison: the newest run file that tested more than one model (file names sort by date)
    multi = {}
    for r in runs:
        multi.setdefault(r["file"], set()).add(r["model"])
    cmp_file = max((k for k in multi if len(multi[k]) > 1), default=max(multi))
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
    l_runs = [r for r in g_runs if r["file"] == cmp_file]  # top stats: only the run in the model table
    l_total = sum(r["generated"] for r in l_runs)
    l_passed = sum(r["passed"] for r in l_runs)
    l_fmt = 0
    for r in g_runs:
        notes = (SAMPLES / f"{r['sample']}.txt").read_text() if (SAMPLES / f"{r['sample']}.txt").exists() else ""
        for q in r["questions"]:
            if q["check"]["ok"]:
                continue
            if all(x.startswith(FORMAT) for x in q["check"]["reasons"]):
                fmt += 1  # broken shape (e.g. 5 options), not a content error: counted, not shown as a card
                l_fmt += r["file"] == cmp_file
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
    if hc is not None:
        hc["kept_total"] = kept_rows()
    for c in caught:
        v = (hc or {}).get("verdicts", {}).get(c["question"].strip().lower().replace("|", "/"))
        c["person"] = {"y": "right to remove", "n": "wrong to remove"}.get(v, "not checked yet")
    out = {
        "model": MODEL,
        "comparison_run": cmp_file,
        "models": models,
        "raw": {"runs": len(l_runs), "questions": l_total, "passed": l_passed, "removed": l_total - l_passed,
                "format_removed": l_fmt, "files": [cmp_file]},
        "caught": caught,
        "hand_check": hc,
        "planted": planted,
    }
    OUT.write_text(json.dumps(out, indent=1))
    print(f"wrote {OUT.relative_to(ROOT.parent)}: {total} questions, {len(caught)} caught, planted={planted is not None}")


if __name__ == "__main__":
    main()
