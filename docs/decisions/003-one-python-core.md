# 003 — One Python core, model runs through the brain's runner

Status: proposed (2026-12-01)
## Context
Within the subscription, no paid APIs. Hivewood and the factory already run `claude -p`
through the brain package.
## Decision
Package `director` (Python 3.12, uv), one CLI. Model calls use `brain.claude` (headless
`claude -p`, prompt files, JSON schema answers, tools only when named). The `brain` package
is pinned to a commit, like in Hivewood.
## Why
One runner for the studio; tests use fake answers, so CI never calls Claude.
## Alternatives
TypeScript next to Remotion: would duplicate the runner. Anthropic API: costs money.
