# 009 — Assembly is its own project; the director hands it only a shotplan

Status: accepted (2026-12-01)
## Context
Interview round 2: a separate `assembly` from the start; paid engines and cost tracking later.
## Decision
`assembly` is a new repository with its own gates. Input: a `shotplan` and the consumer's
assets; output: a video. One adapter per engine; Remotion first, grown from Hivewood's
renderer. Cost fields of the plan are filled there.
## Why
The director stays free of engines, so a paid engine or a server later changes `assembly`
only.
## Consequences
Before reel 002 can be rendered from a plan, `assembly` needs its own interview and a first
adapter; the director's tasks do not wait for it (plans are tested by the check).
