# One-word commands for the whole build. Run `just` to see them all.
# Lessons from Money Talks #3: one command to start the demo, one to ship.

port := "8000"

# List the commands
default:
    @just --list

# Install everything (fast, from the lockfile). Run once on a new machine.
setup:
    uv sync

# Run the backend and reload on every save (for building)
dev:
    uv run uvicorn backend.app:app --reload --port {{port}}

# Start the backend in the background for a demo; log goes to run/server.log
start:
    @mkdir -p run
    @if lsof -tiTCP:{{port}} -sTCP:LISTEN >/dev/null; then echo "already running on :{{port}}"; else nohup uv run uvicorn backend.app:app --port {{port}} > run/server.log 2>&1 & echo $! > run/server.pid; fi
    @for i in $(seq 1 30); do curl -sf http://127.0.0.1:{{port}}/api/health >/dev/null && break; sleep 1; done
    @just status

# Stop the background backend
stop:
    @pids=$(lsof -tiTCP:{{port}} -sTCP:LISTEN); if [ -n "$pids" ]; then kill $pids; for i in $(seq 1 20); do lsof -tiTCP:{{port}} -sTCP:LISTEN >/dev/null || break; sleep 0.5; done; echo "stopped :{{port}}"; else echo "not running"; fi

# Stop, then start again
restart: stop start

# Is it up and answering?
status:
    @curl -sf http://127.0.0.1:{{port}}/api/health && echo "  <- up on :{{port}}" || echo "DOWN on :{{port}}"

# Run all tests
test:
    uv run pytest -q

# Look for keys or private paths (prints nothing when clean). Works before `git init` too.
scan:
    #!/usr/bin/env bash
    pat='sk-[A-Za-z0-9_-]{16,}|Bearer [A-Za-z0-9_-]{20,}|/Users/[a-z]+|lafazan'
    if git rev-parse --git-dir >/dev/null 2>&1; then hits=$(git grep -nE "$pat" -- . ':!justfile'); else hits=$(grep -rnE "$pat" . --exclude=justfile --exclude-dir=.venv --exclude-dir=node_modules --exclude-dir=.git --exclude-dir=run); fi
    if [ -n "$hits" ]; then echo "$hits"; echo "SECRET SCAN FAILED: fix the lines above"; exit 1; fi
    echo "scan clean"

# Before every push: tests, secret scan, then push the commit you already made
ship: test scan
    git push origin HEAD

# After a push to the demo machine: restart and check it answers
redeploy: restart status

# Fresh machine to running demo in one command
demo: setup start
