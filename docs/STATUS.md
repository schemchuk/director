# STATUS

Handoff for the next session (updated 2026-12-04).

- **Gate:** 5, code. Tasks approved ("так" 2026-12-04, PR #4, checked against the
  producer's needs: T01-T06 first).
- **Done:** T01 (PR #5, 2026-12-04): package, CLI `director --version`, ruff, mypy strict,
  pytest, pre-commit, CI (tests + gitleaks). No `brain` dependency yet: pinned in T06.
  T02 (PR #6, 2026-12-04): `schema/script.v1.json`, `schema/shotplan.v1.json`, generic
  samples, `director.contracts` (pick by major, id checks), `director validate
  script|plan|findings <file> [--script <s>]`; dependency `jsonschema`. A silent payoff is
  an action with `payoff: true`; a beat may have `role` (`hook`, `payoff`, ...) for T03.
  T03 (PR #7, 2026-12-04): `director.check` primitives, five rules in `knowledge/rules/`
  with pass/fail examples in `examples/rules/`, `director check <plan> --script <s>
  [--json]` (exit 0 pass, 1 fail, 2 invalid); dependency `pyyaml`.
  T04 (PR #8, 2026-12-04): `knowledge/styles/{lively-comedy,action-ad}.yaml` (choices in
  words and lists for the T06 prompt; `rules` tune base rules or add `<style>/<id>` rules),
  primitives `shot_length_range`, `cut_rhythm`, `examples/styles/`, `director styles
  [--json]`; `check` judges by the plan's `style` or `--style`. The ad's final packshot is
  guidance only, no primitive checks it yet.
  T05 (PR #9, 2026-12-04): six notes in `knowledge/craft/` (hooks, shot-list, vertical-frame,
  cuts, dialogue-and-reactions, silent-payoffs) in `shotplan/v1` terms, rewritten from
  DirectorSKILL and yt-script (both MIT, in `NOTICE`); `knowledge.craft()` loads them; tests
  keep each note credited, under 6000 chars, and naming only contract words in backticks.
- **Born from:** Hivewood session 2026-12-01 (reel 002 felt bland; see BRIEF.md).
- **Skills installed in `~/.claude/skills` for this work (2026-12-01):** `cinematic-director`
  (DirectorSKILL c65ae0d, MIT) and `threejs-*` (CloudAI-X/threejs-skills 0e18186, MIT).
- **Open, outside this repo:** moving hivewood, beekeeper-ai-integrator, postpilot and
  my_vision_of-_the_world into `~/VS_Code_projects/studio/` after the Hivewood 002 release
  (services, `.venv`, brain `projects.toml`, Claude memory paths).
- **Producer** (`../producer`, `schemchuk/producer`): one of the director's learning sources.
  Its findings come as `findings/v1` (`schema/findings.v1.json`, ADR 010, 2026-12-03).
- **Led by the producer (2026-12-03, his word):** it directs the team and may change this
  repo; the task order follows its needs.
- **Next step:** T06, direct: `prompts/direct.md` (style choices + all `knowledge.craft()`
  notes) and answer schema; `director direct <script> --style <s> --contract v1` through
  `brain.claude` (pin `brain` to a commit); check, failures back to the model, at most 3
  rewrites. After T07, open `assembly` with its own interview (he agreed with the plan in
  chat 2026-12-01).
