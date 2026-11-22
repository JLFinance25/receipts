# Code starter (from the Money Talks #3 lessons)

Python backend with uv (fast installs) and just (one-word commands). Needs `uv` and `just` (both on this Mac since 2026-11-22).

| Command | What it does |
|---|---|
| `just demo` | Fresh machine to running backend: install, start, check |
| `just dev` | Run while building; reloads on save |
| `just start` / `stop` / `restart` / `status` | Background server for demos (log: run/server.log) |
| `just test` | All tests |
| `just scan` | Secret scan of tracked files; fails if a key or private path is found |
| `just ship` | test + scan, then `git push` the commit you already made |

First: `git init` here, and `git remote add origin <url>` before `just ship`.
Replace `backend/app.py`'s `/api/ask` with the real thing. Keep `/api/health`; `start` and `status` use it.
Port: change `port` at the top of `justfile`. Add packages with `uv add <name>`.
