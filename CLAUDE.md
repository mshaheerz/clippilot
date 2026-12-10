# ClipPilot

Read `IMPLEMENTATION-STATE.md` first: it says what exists, where, and what is left, so you do not
need old chat history. After every change, update it (feature table, known gaps, one change-log line)
in the same commit.

- Push with plain `git push` (remote uses SSH alias `github-personal`); never the default github.com key.
- Never commit `.env`, `client_secret*.json`, `data/`, `output/`, `work/`.
- Tests must never write to the real `data/` (used videos, logs, progress).
