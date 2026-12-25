# Director

Read BRIEF.md (Volodymyr's intent) and docs/STATUS.md (where we are) before anything else.

Volodymyr's general rules are mandatory here and load by themselves (`~/.claude/CLAUDE.md`,
`~/.codex/AGENTS.md`). This file holds only project facts and narrower rules.

## Asking him (T28)
Ask in the bot: `director ask "<context>\n<question?>" "<answer>" "<answer>" [--silence <answer>]`
(2-4 answers, up to 40 characters each); `director bot proposals <id>` shows his answer. A
"так / ні" decision stays a proposal (`director send proposal`).

## Neighbours
- `../producer`: leads the team, the director included (his word, 2026-12-03). It may change
  this repo by its rules and gates, sets which work comes first by its needs, and is one of
  the director's learning sources.
- `../../../hivewood`: first consumer. Its reel 002 is the test case.
- `../../../beekeeper-ai-integrator`: the beekeeper factory, a future consumer. Do not change it
  from this project.
- `../postpilot`: publishing. Not a director concern.
- The director stays generic: no heroes, worlds or casts of any consumer project in here.
