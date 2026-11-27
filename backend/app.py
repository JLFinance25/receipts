"""Receipts: turn your notes into a practice quiz where every answer shows where it came from."""
from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from . import llm  # noqa: E402
from .fallback import make_basic_quiz  # noqa: E402
from .generate import NotesProblem, make_quiz, validate_notes  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FRONT = ROOT / "frontend"
SAMPLES = ROOT / "samples"

app = FastAPI(title="Receipts")

_WORDS = {"us": "US", "bio": "Biology", "chem": "Chemistry", "econ": "Economics", "gov": "Government"}


def _title(stem: str) -> str:
    """'messy-gov-federalism' -> 'Messy Government Federalism'; keeps short forms readable."""
    return " ".join(_WORDS.get(w, w.capitalize()) for w in stem.split("-"))


class QuizRequest(BaseModel):
    notes: str
    n: int = 5
    basic: bool = False  # True = backup quiz without AI


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/status")
def status():
    return {"ai_up": llm.is_up(), "model": llm.DEFAULT_MODEL}


@app.get("/api/samples")
def samples():
    return [
        {"id": p.stem, "title": _title(p.stem), "text": p.read_text()}
        for p in sorted(SAMPLES.glob("*.txt"))
    ]


@app.post("/api/quiz")
def quiz(body: QuizRequest):
    try:
        if body.basic:
            result = make_basic_quiz(validate_notes(body.notes), body.n)
            if not result["questions"]:
                return JSONResponse({"error": "none_passed", "message": result["stats"]["note"], "dropped": []}, status_code=422)
            result["notes_used"] = validate_notes(body.notes)  # highlight spans point into this exact text
            return result
        result = make_quiz(body.notes, body.n)
    except NotesProblem as e:
        return JSONResponse({"error": "notes", "message": str(e)}, status_code=400)
    except llm.ServiceDown as e:
        return JSONResponse(
            {"error": "service", "message": f"{e} Your notes are safe. You can try again, or make a basic quiz without AI."},
            status_code=503,
        )
    except llm.BadOutput as e:
        return JSONResponse({"error": "ai_output", "message": f"{e} Please try again."}, status_code=502)
    if not result["questions"]:
        return JSONResponse(
            {
                "error": "none_passed",
                "message": "The AI wrote questions, but none passed the check against your notes. Try again or add more detail to your notes.",
                "dropped": result["dropped"],
            },
            status_code=422,
        )
    result["notes_used"] = validate_notes(body.notes)  # highlight spans point into this exact text
    return result


@app.get("/")
def index():
    return FileResponse(FRONT / "index.html")


app.mount("/static", StaticFiles(directory=FRONT), name="static")
