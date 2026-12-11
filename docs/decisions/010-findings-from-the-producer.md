# 010 — Findings from the producer by a versioned contract `findings/v1`

Status: accepted 2026-12-03 (proposed by the producer, its ADR 005 approved by him 2026-12-02;
the producer may change this repo by its gates, his word 2026-12-03)
## Context
The producer leads the team and is one of the director's learning sources (spec, "Who uses
it"). It reads the retention numbers of the consumers' videos and finds the moments where
viewers leave or rewatch. The director needs those findings in its weekly learning (ADR 006)
in a form it can check, without any consumer's lines or world coming into this repo.
## Decision
A third contract, `schema/findings.v1.json`, owned here like `script/v1` and `shotplan/v1`
(ADR 002), with a sample in `schema/samples/`. The producer writes one file per run to
`~/.local/share/producer-data/findings/`; `director learn` reads it there (T11). A finding
names the source (project, video id, episode and plan id when known), the moment (seconds
and share of the video), the beat or shot by id, what the numbers show, a hypothesis, a
confidence and the producer's rule id. It never holds the text of a line. The producer keeps
a copy of the schema pinned to the commit here.
## Why
Same pattern as ADR 002: checked JSON, a major per breaking change. Ids join a finding to
the plan exactly, and keep consumers' words out of a generic repo.
## Alternatives
Free text notes: cannot be checked or joined to a plan. Findings as PRs into `knowledge/`:
the producer would write the director's lessons instead of the director learning them.
## Consequences
`director learn` gains a second numbers source; a finding is a candidate, not a lesson, and
goes through the same tests (ADR 006). New finding kinds (for example "how made" cards from
growing channels) come as a minor of v1 that old readers skip, or as v2.

## Amendment 2026-12-03: a line as a target
Videos made without a director's plan (Hivewood today) have only lines in their `stats/v1`
timeline, so a finding may point at a `line_id` alone (by id, never its text). Changed in
v1 itself, not as v2: no file had been written and no reader existed yet (his "так" in the
producer's session 2026-12-03, before its T06).

## Amendment 2026-12-11: a platform's video id
`source.video_id` is an id the platform gave, and a YouTube video id may start with `-` or
`_`; the shared `id` pattern refused it. A separate `platform_id` pattern (leading `-` and
`_` allowed) now holds it; every other id keeps the stricter pattern. Loosening a pattern
only, so still v1: old files stay valid.
