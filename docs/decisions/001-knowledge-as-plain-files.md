# 001 — Knowledge lives in plain files in git

Status: proposed (2026-12-01)
## Context
Spec F3, F4, F6: rules and styles grow, learn by themselves and must roll back with one
command.
## Decision
Rules, styles and craft notes are YAML and Markdown files under `knowledge/`, each rule and
style with passing and failing examples under `examples/`. Git history is the lesson log.
## Why
Readable on GitHub (portfolio), diffable, testable in CI, and a rollback is a `git revert`.
## Alternatives
A database: no review, no history for free. Prompt text only: cannot be tested.
## Consequences
Hundreds of files at most; no search engine needed.
