# 02 — Architecture

Status: approved 2026-12-01 (his "так", gate 3). Source: `docs/01-spec.md`.
Each major choice has a decision record in `docs/decisions/` (ADR: options, decision, why).

Principle: build it the way the brain is built, and reuse what the brain and Hivewood
already proved (the `claude -p` runner, the Telegram client, the data clone, the plugin).

## Picture

```
 consumer project (Hivewood, factory)          Claude Code session (any project)
   script.json (contract script/v1)              plugin "director": skill + MCP tools
        |  `director direct` (CLI, JSON in/out)        |  direct / check / styles / lessons
        v                                              v
   +----------------- director core (Python, live clone ~/.local/share/director) ------+
   |  knowledge/: rules, styles, craft notes  (plain files, the only thing that learns) |
   |  direct: claude -p (style + rules + script) -> shotplan -> check -> rewrite <= 3   |
   |  check: deterministic code over the plan; rules are data built from primitives     |
   |  learn (daily timer):  numbers + web -> lessons -> tests -> commit+push / drop     |
   |  skills: find -> license + safety check -> vendor into plugin / proposal          |
   +------------------------------------------------------------------------------------+
        |  shotplan.json (contract shotplan/v1)               | reports, proposals
        v                                                     v
   assembly (separate project): one adapter per engine     director bot (Telegram)
   Remotion first; cost fields filled here later            так / ні buttons, voice
```

## Parts

1. **Two contracts** (ADR 002): `script/v1` (what a consumer sends) and `shotplan/v1` (what
   it gets back), both JSON Schema files in `schema/`, versioned by major number and kept
   side by side. Lines and silent actions in a script carry ids; shots point to them, so
   the check needs no guessing. The plan has optional cost fields for `assembly`.
   A third contract, `findings/v1` (ADR 010), is read, not written: the producer's findings
   about moments in the consumers' videos, joined to plans by plan id in learning.
2. **Knowledge as plain files** (ADR 001): `knowledge/rules/*.yaml`, `knowledge/styles/*.yaml`,
   `knowledge/craft/*.md` (direction craft rewritten from DirectorSKILL, credited), each
   rule and style with `examples/rules/<name>/{pass,fail}/*.json` (styles alike). Nothing about any consumer's
   heroes or world.
3. **One Python core** (ADR 003): package `director` with `contracts`, `knowledge`, `direct`,
   `check`, `learn`, `skills`, `bot`, one CLI `director`. Model runs go through the brain's
   shared `claude -p` runner (subscription, JSON answers, no tools unless named).
4. **Deterministic check** (ADR 004): the check is code, not a model. A rule in YAML names a
   primitive from a fixed set (`min_shots`, `line_has_shot`, `payoff_has_shot`,
   `shot_length_range`, `cut_rhythm`, `total_length`, ...) and its parameters, per style if
   needed. Same plan, same verdict, testable in CI. Direct: the model writes the plan, the
   check judges it, failures go back to the model, at most 3 rewrites (spec F2).
5. **Delivery: live clone + CLI + plugin** (ADR 005): a data clone `~/.local/share/director`,
   always on `main`, is what consumers run (`uv run --project ~/.local/share/director
   director direct ...`), so new knowledge reaches every consumer at once. A Claude Code
   plugin from this repo gives sessions a skill and MCP tools `direct`, `check`, `styles`,
   `lessons`. Consumers pin only the contract major, never the knowledge.
6. **Self-learning** (ADR 006): `director learn`, a daily systemd user timer on his machine (T21; weekly until 2026-12-15).
   Reads platform numbers that consumers already collect (Hivewood's stats), joined to
   plans by plan id; searches the web through `claude -p` with web tools only; proposes
   lessons as changes to knowledge files only, never to code. A lesson is kept only if its
   tests and all existing examples pass; then one commit per lesson on `main`, pushed, and
   CI runs again. `director rollback <lesson>` reverts that commit. Numbers lessons need a
   minimum sample (start: 10 reels per style). A new check primitive is code, so it becomes
   a proposal for a normal task, not a lesson.
7. **Skills** (ADR 007): `director skills find|add|list`. A free skill with an allowed
   license (MIT, Apache-2.0, BSD, CC0) is pinned to a commit, checked (static scan for
   scripts, network calls and secrets, plus a model review for hidden instructions),
   vendored into the plugin's `skills/vendor/<name>/` with its license and a record in
   `skills.lock.yaml`, then reported. A paid, account or key need becomes a proposal.
8. **Director bot** (ADR 008): its own Telegram bot on his machine (systemd, long polling),
   reusing the brain's Telegram client and voice transcription. Sends learning reports,
   skill reports and proposals; proposals have "так / ні" buttons; a voice answer is
   transcribed and read as yes, no or a question. Silence on a proposal means no.
9. **Assembly boundary** (ADR 009): `assembly` is a separate project with its own gates. The
   director hands it a `shotplan` file and nothing else; the consumer adds its assets. The
   first adapter (Remotion) is built there, starting from Hivewood's renderer.

## Flows

- **Direct (per reel):** consumer writes `script.json` -> `director direct` -> plan + check
  report (`ok` or failures after 3 rewrites) -> consumer hands the plan to `assembly`.
- **Learn (daily, T21):** numbers + web -> candidate lessons -> tests -> kept lessons committed
  and pushed -> report in Telegram with rollback commands.
- **Skill need:** a run that lacks a capability writes a need -> `director skills find` ->
  free: check, vendor, report; paid: proposal in Telegram, wait for "так".

## Safety

- The model never edits code or tests; lessons touch `knowledge/` only, skills touch
  `plugin/skills/vendor/` and `skills.lock.yaml` only. Both are checked by CI on every push.
- Secrets are guarded by gitleaks (pre-commit hooks + CI). The brain's leak guard on his
  words is off by his choice (brain, 2026-12-02).
- Secrets (bot token) only in `.env`; nothing is bought without his "так".

## Costs

- Claude: per reel 1-4 short runs (plan + rewrites); daily learning a few runs with web
  tools. Within the subscription; checked against limits in the first week.
- Telegram, systemd, GitHub Actions: free. Paid engines: none for now (spec).

## Stack

Python 3.12, uv, ruff, mypy strict, pytest, jsonschema, GitHub Actions: as in the brain and
Hivewood. The `brain` package (pinned to a commit) for the runner, Telegram and voice.
New here: none beyond what the brain introduced.
