#!/bin/zsh
set -eu
cd -- "${0:A:h}"
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
if ! curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null; then
  open -gj -a Ollama
  for attempt in {1..20}; do
    curl -fsS --max-time 1 http://127.0.0.1:11434/api/tags >/dev/null && break
    sleep 1
  done
fi
if ! ollama show llama3.2 >/dev/null 2>&1; then ollama pull llama3.2; fi
if [[ ! -x .venv/bin/python ]]; then python3 -m venv .venv; fi
if ! .venv/bin/python -c 'import ollama, icalendar, filelock' 2>/dev/null; then
  .venv/bin/python -m pip install -r requirements.txt
fi
exec .venv/bin/python inbox.py --port 0 --state-dir "$PWD/.hhd-state"
