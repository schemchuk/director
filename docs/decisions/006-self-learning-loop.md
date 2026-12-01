# 006 — Weekly self-learning, gated by tests, one commit per lesson

Status: proposed (2026-12-01)
## Context
Spec F6: learn from numbers and the web, no approval, safe rollback, a report.
## Decision
`director learn` on a weekly systemd user timer. Sources: consumers' platform numbers joined
to plans by plan id (minimum 10 reels per style before a numbers lesson), and the web via a
`claude -p` run allowed only web search and fetch. Output: lessons as changes to
`knowledge/` and `examples/`. Each lesson is applied alone, the full test suite runs, and it
is kept (one commit on `main`, pushed) or dropped (logged). The report lists kept and
dropped lessons, their sources and `director rollback <lesson>` for each.
## Why
Learning without a human must not be able to break code or old behaviour that tests prove.
## Alternatives
Learning on every reel: too little signal, too many runs. Approval of each lesson: he
chose no approval.
## Consequences
A lesson from the web is only as good as its examples; weak ones are visible in the report.
