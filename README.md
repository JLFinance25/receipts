# Receipts

**Practice quizzes from your own notes. Every answer shows where it came from.**

Paste your class notes. A free, open AI model running on your own computer writes multiple-choice questions.
Before you see them, plain code checks each one: the sentence the AI quoted must really be in your notes, and it
must contain the correct answer. Questions that fail are thrown out. When you answer, the source sentence is
highlighted in your notes (your "receipt"), so you reread the right spot instead of trusting the AI.

Built for the Global AI Builder's Challenge (Nov 21–28, 2026).

![A wrong answer: the correct option, the receipt slip, and the source sentence highlighted in the notes](docs/screens/r2-biology-receipt.png)

Long, messy notes work too (7,746 characters, French Revolution sample):

![Quiz from long messy notes with the receipt highlighted](docs/screens/r2-french-long-notes.png)

How we test it (every number comes from the files in `eval/`): open `/static/proof.html` while the app runs.

## Run it

Needs: [uv](https://docs.astral.sh/uv/) (Python), [just](https://github.com/casey/just) (optional), and
[Ollama](https://ollama.com) with one model:

```bash
ollama pull gemma4:e4b
cp .env.example .env        # no API keys needed
just setup && just start    # or: uv sync && uv run uvicorn backend.app:app --port 8000
```

Open http://localhost:8000, pick a sample note (or paste your own), and click **Make my quiz**.
If Ollama runs on another computer, set `OLLAMA_URL` in `.env`.

| Command | What it does |
|---|---|
| `just start` / `just stop` | Run the app in the background (log: `run/server.log`) |
| `just test` | Run the tests (no AI server needed; the AI is faked in tests) |
| `just scan` | Check for keys or private paths before pushing |
| `PYTHONPATH=. uv run python eval/run_eval.py` | Model comparison + checker numbers (needs Ollama) |

## How it works

```
notes ──> AI writes questions + a word-for-word quote for each (Ollama, JSON schema output)
      ──> checker (backend/verify.py, no AI): quote found in notes? answer supported by that passage? no other option fits it better?
            ├─ pass  -> shown to the student, with the passage position for highlighting
            └─ fail  -> removed (listed under "removed by the checker"); one extra round if too few pass
```

- `backend/generate.py`: prompt, long-notes chunking, retry on bad AI output, answer-order shuffle.
- `backend/verify.py`: the grounding checker.
- `backend/fallback.py`: basic fill-in-the-blank quiz with **no AI**, used when the AI server is down.
- `frontend/`: one page, plain HTML/CSS/JS.

## When something goes wrong

| Problem | What happens |
|---|---|
| Notes empty, too short (<300 characters) or mostly symbols | Clear message; your notes stay in the box |
| AI server offline or model missing | Warning; "Try again" or "Make a basic quiz (no AI)" |
| AI returns broken output | One automatic retry; then a clear error |
| AI question not backed by the notes | Removed before you see it |

## Limits (known)

- The checker rejects heavily reworded quotes (small rewordings can pass), even if the question is true (strict on purpose).
- It checks that the correct answer is in the notes; it does not prove the wrong options are wrong.
- It checks that the answer is in the notes, not that the question really asks for it (a true fact can be marked for the wrong question; see `tests/test_core.py`, `..._known_limit`).
- It compares words, not meaning, so it can't see word order ("absorbs green, reflects red" vs the reverse).
- On long notes, an earlier test drew no questions from the last third (`eval/r2/french.json`). Fixed Nov 27: each part of the notes now gets its share. In one live run after the fix, questions reached 84% of the way through.
- Text only (paste). No PDF or images yet.

## How we test it

- `just test`: 82 automated tests (no AI needed).
- `eval/run_eval.py`: the AI writes quizzes from every sample with the checker OFF; every raw question is then scored by the checker. Results in `eval/results/`.
- `eval/planted.py`: takes questions that passed and breaks them on purpose (wrong answer key, quote from another note, edited quote) to measure what the checker catches. No AI needed.
- `eval/HAND-CHECK.md`: a person checks kept and removed questions against the notes.
- The proof page (`/static/proof.html`) is built from these files by `eval/make_proof.py`.

## Credits and licences

- This project's code: MIT License (see `LICENSE`).
- [Ollama](https://github.com/ollama/ollama) (MIT) runs the model. Default model: Google **Gemma 4** (`gemma4:e4b`, Apache-2.0); also tested: Llama 3.2 3B (Llama 3.2 Community License), and in an older run Qwen3 8B (Apache-2.0).
- FastAPI, Uvicorn, httpx, python-dotenv (open-source Python libraries, see `pyproject.toml`).
- Sample notes in `samples/` were written by Claude for this project.
- Most of the code was written by Claude Code (AI coding assistant), directed and checked by Jayden. See the Devpost page for the AI-use disclosure.
