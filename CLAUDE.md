# Director

Read BRIEF.md (Volodymyr's intent) and docs/STATUS.md (where we are) before anything else.

Uses Volodymyr's brain: his rules for coding agents come into every Claude Code session from
the brain plugin. Agents without the plugin read `~/.local/share/brain/rules/*.md` at session
start. This file holds project facts only; where it says more than the brain, this file wins.

## Process
Built by the gates of the brain (`docs/00-interview.md` .. `docs/03-tasks.md`). No code and
no stack choice before gate 3. Task branches: `feat/<task-id>-<slug>`.

## Asking him (T28, his word 2026-12-17)
Whenever a session or a job here needs an action from him, ask it in the bot with the answers
that work: `director ask "<context>\n<question?>" "<answer>" "<answer>" [--silence <answer>]`
(2-4 answers, up to 40 characters each); `director bot proposals <id>` shows his answer. A
"так / ні" decision stays a proposal (`director send proposal`). A report never asks.

## Neighbours
- `../producer`: leads the team, the director included (his word, 2026-12-03). It may change
  this repo by its rules and gates, sets which work comes first by its needs, and is one of
  the director's learning sources.
- `../../../hivewood`: first consumer. Its reel 002 is the test case.
- `../../../beekeeper-ai-integrator`: the beekeeper factory, a future consumer. Do not change it
  from this project.
- `../postpilot`: publishing. Not a director concern.
- The director stays generic: no heroes, worlds or casts of any consumer project in here.
