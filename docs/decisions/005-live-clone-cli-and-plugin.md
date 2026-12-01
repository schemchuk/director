# 005 — Delivery: a live clone run by CLI, plus a Claude Code plugin

Status: proposed (2026-12-01)
## Context
Spec F4: knowledge reaches consumers at once; contract breaks do not.
## Decision
A data clone `~/.local/share/director`, always on `main`, pulled before each run and by the
learning job. Consumers call it as a CLI (`uv run --project ~/.local/share/director director
direct --contract v1 ...`), JSON in, JSON out. A plugin from this repo gives Claude Code
sessions a skill and MCP tools `direct`, `check`, `styles`, `lessons`, run from the same clone.
## Why
The brain's proven shape (its ADR 010). Importing the package would freeze knowledge at
the pinned commit; a CLI on a live clone does not, and the contract flag protects the format.
## Alternatives
Pinned package in each consumer: no "at once". A web service: needs hosting, not free.
## Consequences
Consumers run on his machine (they already do). CI of a consumer uses recorded plans.
