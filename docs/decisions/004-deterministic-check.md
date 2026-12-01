# 004 — The check is code; rules are data built from fixed primitives

Status: proposed (2026-12-01)
## Context
Spec F2 and F6: the check is the only guard, with no human in the loop, and learning may
add rules by itself.
## Decision
A fixed set of check primitives in code (`min_shots`, `line_has_shot`, `payoff_has_shot`,
`shot_length_range`, `cut_rhythm`, `total_length`, ...). A rule file picks a primitive and
its parameters, optionally per style. The model writes plans; it never judges them.
## Why
Same plan, same verdict; every rule is proven by its examples in CI. Learning can tune and
combine rules, but a new kind of rule needs code and a reviewed task.
## Alternatives
A model as judge: drifts between runs, cannot block reliably, cannot be tested.
## Consequences
Taste that code cannot measure (is the joke funny) stays with platform numbers.
