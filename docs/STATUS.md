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
  T06 (PR #10, 2026-12-04): `prompts/direct.md` + `direct.schema.json` (shotplan/v1 shots,
  flat: `claude --json-schema` refuses `$schema`/`$ref`), `director.direct`, `director direct
  <script> [--style] [--contract v1] [--out]` (exit 0 pass, 1 fail, 2 bad input, 3 model
  error). At most 3 answers (first + 2 rewrites), failures go back with the last plan.
  `brain` pinned to `31057e7`; CI reads the private repo with `BRAIN_READ_TOKEN`
  (fine-grained, Contents read-only on `schemchuk/brain`, expires 2027-12-04). Live smoke:
  the sample passes in both styles on the first answer.
  T07 (PR #11, 2026-12-04): `director.live`; live clone set up at `~/.local/share/director`
  (`uv sync` done). Before `direct` from it: on `main` or refuse (exit 2), then pull
  (rebase); offline only warns. `director where`; `docs/consumers.md`. Live: `direct` from a
  folder outside the repo passed on the first answer through the clone.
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
- **Assembly (2026-12-04):** interview round 1 asked here; the producer, asked by a
  read-only session in its repo, agreed and set the order: assembly gates 1-4 now (its own
  folder `../assembly`, local git, BRIEF.md + round 1), the director's T15 alongside as its
  first real input, then T08-T11. It also noted the director's scope (short vertical,
  10-60 s) must widen later for its channels (16:9, long, narration): a change by our gates.
- **Assembly gates 1-4 closed** (2026-12-04, `schemchuk/assembly`, public, tasks T01-T11);
  its T11 (reel 002) waits for our T15. Its 2D v1 fails `overhead`, `pov`, `crane`, `orbit`
  (`assembly capabilities --json`, its ADR 005).
- **Next step (his word 2026-12-04, from this folder, new window):**
  1. A Hivewood task, by Hivewood's gates (task in its `docs/03-tasks.md`, his "так", PR):
     `hivewood script <episode>` writes `script/v1` from `episodes/<id>/episode.yaml`:
     lines verbatim, beats and silent actions (the payoff) from `hook`, `situation`,
     `loop`; the words of his world are Hivewood's, not the director's. Work in a git
     worktree of Hivewood from `origin/main` (its live checkout runs the service, commits
     content on `main` unpushed: never branch or edit there). Not the factory.
  2. T15 here: `direct` reel 002 in both styles, `check` the old one-frame plan,
     `docs/acceptance.md` (no hero names). Keep plans off the moves assembly's 2D v1
     cannot render (above), a small change inside T15.
