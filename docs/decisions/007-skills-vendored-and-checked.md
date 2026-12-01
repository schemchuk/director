# 007 — Free skills are vendored after a check; paid needs become proposals

Status: proposed (2026-12-01)
## Context
Spec F7: the director grows its own skills; a stranger's skill can carry hidden orders.
## Decision
Free skills with MIT, Apache-2.0, BSD or CC0 license are pinned to a commit, scanned
(scripts, network calls, secrets, install hooks) and reviewed by a model for hidden
instructions, then copied into `plugin/skills/vendor/<name>/` with the license and a line
in `skills.lock.yaml`. Anything with a cost, an account or a key is never installed: it
becomes a proposal (what, why, one-off and monthly cost, benefit to quality and income,
set-up steps).
## Why
Vendoring makes every skill visible in git and removable by revert; nothing changes in
`~/.claude` behind his back. (Vendoring: keeping a copy of a dependency in the repo.)
## Alternatives
Install into `~/.claude/skills`: invisible, affects every project. Ask for every skill:
he chose free ones without asking.
