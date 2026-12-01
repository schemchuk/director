# 002 — Two versioned JSON Schema contracts: script and shotplan

Status: proposed (2026-12-01)
## Context
Spec F1, F4, F5: engine-agnostic plan, breaking changes as new versions, plans traceable.
## Decision
`schema/script.v1.json` and `schema/shotplan.v1.json`. Lines and silent actions have ids;
shots reference them. A plan has `id`, `contract`, `style`, `length`, `format`, and optional
`cost` fields for `assembly`. A breaking change adds `v2` next to `v1`; the director answers
in the major the consumer asks for until no consumer uses the old one.
## Why
JSON Schema is checked the same way in Python and TypeScript (Remotion side). Ids make the
check exact instead of guessed. (Semantic versioning: a major number changes only when old
readers would break.)
## Alternatives
Free text plan: cannot be checked. One schema without versions: every change breaks someone.
