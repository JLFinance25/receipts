#!/bin/bash
# Light PC eval run for Receipts, Mon Nov 23 after 21:00 (PC GPU rule: Receipts only after 21:00, light).
# Waits until START, checks the PC GPU lock, takes it, runs gemma4:e4b on all samples x2, releases the lock,
# unloads the model, rebuilds frontend/proof.json. Never starts a model on the Mac. Logs to eval/tonight.log.
set -u
cd "$(dirname "$0")/.."
LOG=eval/tonight.log
START="${START:-21:05}"
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }

say "waiting until $START"
until [ "$(date +%H:%M)" \> "$START" ] || [ "$(date +%H:%M)" = "$START" ]; do sleep 60; done

# the PC must be free: no lock file, GPU nearly idle
state=$(ssh -o ConnectTimeout=10 pc "powershell -NoProfile -Command \"if (Test-Path D:\\gpu.lock) { 'LOCKED: ' + (Get-Content D:\\gpu.lock) } else { 'FREE' }; nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits\"" 2>&1)
say "PC state: $(echo $state | tr '\n' ' ')"
case "$state" in
  FREE*) ;;
  *) say "STOP: PC GPU not free, nothing run"; exit 2 ;;
esac
util=$(echo "$state" | tail -1 | tr -dc '0-9')
if [ "${util:-100}" -gt 20 ]; then say "STOP: GPU busy (${util}%), nothing run"; exit 2; fi

# tunnel up?
lsof -nP -iTCP:11435 -sTCP:LISTEN >/dev/null || ssh -f -N -o ExitOnForwardFailure=yes -L 11435:127.0.0.1:11434 pc
ssh pc "powershell -NoProfile -Command \"Set-Content -Path D:\\gpu.lock -Value 'receipts eval (gemma4:e4b, light, ~5 min) by Claude, global-ai-builders'\""
say "lock taken"

set -a; . ./.env; set +a
PYTHONPATH=. uv run python eval/run_eval.py --models gemma4:e4b --repeats 2 >> "$LOG" 2>&1
rc=$?

ssh pc "powershell -NoProfile -Command \"ollama stop gemma4:e4b; Remove-Item D:\\gpu.lock -ErrorAction SilentlyContinue\"" >/dev/null 2>&1
say "eval exit $rc; lock released, model unloaded"
PYTHONPATH=. uv run python eval/planted.py >> "$LOG" 2>&1
uv run python eval/make_proof.py >> "$LOG" 2>&1
say "done"
exit $rc
