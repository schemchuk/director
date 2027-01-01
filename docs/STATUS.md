# STATUS

Handoff for the next session (updated 2027-01-01).

- **T30 merged (#52, 2027-01-01):** voice answers are heard by TinyASR (brain pin 18642a7, its
  ADR 016). `director-bot` restarted on it and reads a real recording. Not seen yet: a voice
  answer of his to a proposal.

- **Learning frozen (his "так" 2026-12-17, producer ADR 015):** `director-learn.timer` is
  disabled by the producer. Findings of one video each taught noise; no lesson comes back until
  a hypothesis has 5-10 videos behind it and his word. `direct` and `check` work as before.

- **T28 (2026-12-17, his word, as the producer's T44):** every request to him is a question
  with the answers that work. `bot.ask` / `director ask`: context, the last line the question
  with "?", 2-4 different answers (up to 40 characters) as buttons, one a row; `--silence`
  names what 7 days of silence mean (else "без відповіді"). `check_question` refuses a vague
  one before it is sent; a report ending in "?" is refused. Questions live with proposals
  (`q-...` ids), answered by a button or his words in a reply; `director bot proposals <id>`
  shows the answer. Free text with 2-4 proposals open asks "Про яку пропозицію це?" with their
  titles; "так чи ні?" after the model's reply or failure carries the proposal's buttons.
- **Next step (2026-12-16):** T27 done (long episode, `lively-comedy-long`, `--reuse`).
  Hivewood T68 can call it: its long script needs `parts`, each moment's `reel`, and
  `--reuse` with each released reel's plan and script. Open MCP sessions must restart
  `director mcp` to see the style and `reuse`.
- **Earlier (2026-12-15):** T24 (PR #41) and T25 (PR #43) done; nothing open here from the
  producer's list, `wanted-checks.yaml` is empty. Open MCP sessions must restart `director
  mcp` to see T24's two rules. For the producer: `script/v1.2` (cast `product`) is new; a
  style that shows a product switches T25's rules on by naming them. Earlier: T21-T23 done.
  Still to see live: a weekday 09:15 run that keeps nothing and sends nothing (both T21 runs
  kept a lesson); a web round that keeps a rule or names the plans it would break (the T23
  live round weighed a rule, kept a note and asked for `payoff-near-end`; no real plans with
  scripts are stored yet, so the gate had nothing to run on). Real plans come once Hivewood's
  daily `direct` runs on the new code and open MCP sessions restart `director mcp`. The
  producer reads `knowledge/wanted-checks.yaml` (5 needs) and writes primitive tasks here.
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
- **Hivewood T29 done** (2026-12-04, schemchuk/hivewood#46): `hivewood beats <episode>`
  writes `out/<id>/script.v1.json`; 002 valid on the first answer.
- **T15 (2026-12-04, PR feat/T15-acceptance):** `--avoid field:values` on `direct` and
  `check` (primitive `avoid`, added per call, not a rule file). `docs/acceptance.md`: both
  styles pass on the first answer, the old one-frame plan fails 12 times; AC1-AC3 hold by
  the rules, AC4 and AC5 open. **Found:** line shots are about half the voiced lines (the
  script carries only the 14 s estimate; the reel runs 17.5 s), so assembly would fail both
  plans on stretch.
- **T15b (2026-12-04, PR #13):** `script/v1.1` line `length_s`, rule `line-fits`.
  Hivewood T29b (schemchuk/hivewood#47) fills it from its timeline. Second run of 002 from
  the live clone: both styles pass on the first answer, line shots 92-100% of the voiced
  lines; AC1-AC4 hold (`docs/acceptance.md`), AC5 waits for assembly. Live pull now under a
  lock (parallel `direct` calls).
- **T08 (PR #15, 2026-12-04):** plugin `director` (`plugin/`, marketplace in the repo root):
  skill `direct-a-reel`, MCP tools `direct`, `check`, `styles`, `lessons` (empty until
  T09) over `director.api` (shared with the CLI), `director mcp` from the live clone.
  Installed for his user (`claude plugin marketplace add ~/.local/share/director`,
  `claude plugin install director@director`); a `claude -p` session in another folder
  listed both styles through the tool.
- **T09 (PR #16, 2026-12-04):** `director lessons apply|list|rollback` (`director.lessons`):
  clean `main` only, pull, knowledge check + `pytest`, kept = one commit `feat(lesson): ...`
  with `Lesson-Id`/`Lesson-Source` trailers, pushed; dropped = restored and logged in
  `.git/director/dropped.jsonl`; paths outside `knowledge/`, `examples/` refused; a rule or
  style written needs its own pass and fail example. MCP `lessons` lists kept ones. Tests no
  longer pin seed knowledge values (a lesson would be judged by a suite that forbids it).
  Live check in a scratch clone: kept + pushed, dropped, refused, rolled back. No real
  lesson applied yet.
- **T10 (PR #17, 2026-12-05):** `director learn web [--topic] [--limit]
  [--json]` (`director.learn`, `prompts/learn-web.md`): `claude -p` with only `WebSearch`,
  `WebFetch`; its input is the knowledge as it stands, the primitives with parameters, the
  example format and past lessons. Each candidate goes through `lessons.apply`: kept,
  dropped or refused (bad lesson, no URL source, over the limit, repeated id). Report
  (kept with rollback command, dropped, refused, each with its source) printed and written
  to `.git/director/reports/learn-web-<time>.md`. Refuses before the model runs when the
  checkout is not a clean `main`. A craft note now credits MIT or a URL (test relaxed).
  Live round in a scratch clone (local bare remote, nothing on GitHub): 2 kept, both craft
  notes on short ads (TikTok creative best practices, Google ABCDs), own words, pushed;
  the model asked for a primitive `product_early` (code: a proposal for a task, not a
  lesson). No real lesson in the live clone yet: the first comes with T13's timer or a run
  by hand.
- **T11 (PR #18, 2026-12-05):** `director learn numbers [--producer] [--limit] [--summary]
  [--json]` (`director.numbers`, `prompts/learn-numbers.md`, no tools): stats folders and
  `findings/` from the producer's `config/projects.toml` (default its checkout, or
  `DIRECTOR_PRODUCER_CONFIG`); `stats/v1`, `v1.1` copied from the producer at `9b2c329`
  (`schema/README.md`), an unknown minor refused by name. Plan id names the style; a style
  needs 10 reels with a plan and a curve, else the model is not asked. A numbers lesson's
  source is a given `stats:<project>/<video>` or `finding:<id>`. Live clone today: 7 reels
  (Hivewood 4, beekeeper 3), none from a plan, 0 findings: no numbers lesson until consumers
  publish reels made by `direct` and write the plan id into their stats.
- **H1 done (2026-12-05):** bot @rezhyser_studio_bot ("режисер"); `.env` here (mode 600,
  ignored) holds `BRAIN_BOT_TOKEN` and `BRAIN_CHAT_ID` (the names `brain.telegram` reads);
  a test message reached him.
- **T12 (PR #19, 2026-12-05):** `director.bot`: `director send report|proposal`, `director
  bot serve|proposals [id]` (exit 0 yes, 1 no/expired, 4 open). Answers by button, plain
  word, voice (whisper) or a longer message read by the model job `bot-answer` (yes, no or
  a question, answered from the proposal). Open 7 days = no. Proposals in
  `~/.local/state/director/proposals/`; token in `~/.config/director/env` (600). Service
  `director-bot` (systemd user, live clone) enabled and running; a live report reached him,
  test proposal `p-20261205-074628-2c47` sent for his button.
- **T13 (PR #20, 2026-12-05):** `director learn` (no source, `director.weekly`): numbers
  round, then web round, each on its own (a failed one is named, the other runs, exit 2);
  one short Ukrainian message through the bot (kept with source and rollback, dropped,
  refused, failures, report paths), cut to one Telegram message; `--no-send`, `--json`.
  `deploy/director-learn.{service,timer}` (oneshot from the live clone, Mon 09:00,
  `Persistent=true`, 2 h timeout) linked, timer enabled: next run Mon 2026-12-07 09:10.
  Manual run through the service (2026-12-05, 2 min): numbers not asked (sample too
  small), web kept 1 (`craft-ad-structure-abcd`, `knowledge/craft/ad-structure.md`, Google
  ABCDs, commit 3c76cd1 pushed by the live clone); the report reached him in Telegram.
  First real lesson in the director.
- **T14 (PR #21, 2026-12-05):** `director skills find|add|list` (`director.skills`,
  `prompts/skill-review.md`, `prompts/skill-find.md`): license file (MIT, Apache-2.0, BSD,
  CC0), static scan, model review for hidden instructions; clean = vendored into
  `plugin/skills/vendor/<name>/` + line in `skills.lock.yaml`, one commit under the suite,
  pushed (remove: `git revert`); key, account or paid need = proposal through the bot.
  Plugin manifest reads `./skills/vendor/`. Live in a scratch clone: Apache skill kept, a
  hidden HTML-comment order refused, a paid renderer proposed, `find` vendored an MIT
  captions skill in 2 min. Live clone: no vendored skill yet (none needed so far).
  Not built: a run that lacks a capability writing a need by itself (architecture "Skill
  need"); `find` is called by hand or by a session for now.
- **T16 (PR #23, 2026-12-05, his "так"):** `--sounds id,id` on `direct` and `check` (MCP
  `sounds`): plan sounds only from the project's list (assembly's id rule), rule `sounds`
  per call like `avoid`. Reel 002 with the consumer's nine sound ids passes in both styles
  on the first answer (`docs/acceptance.md`). The consumer passes its ids in its build step
  (Hivewood T36: `--sounds` from its `sounds/sounds.yaml`; its task, not here).
- **#24 fixed (PR #25, 2026-12-05):** assembly refused 002 at timing (20.27 s for 17.5).
  `line-fits` now asks a shot its lines + 0.25 s between two + 0.25 s tail, no undershoot
  (assembly's numbers, kept as rule params); line shots may pass the style's longest shot
  and are not held against `cut_rhythm`'s mean. New 002 plans in both styles pass assembly's
  timing at 17.6 s (`docs/acceptance.md`).
- **T27 (2026-12-16, from the producer, his "так" 2026-12-15):** long episodes. `script/v1.3`
  `parts` (opening, moment, bridge, finale; each its beats, all beats once in order; a moment
  may name `reel`, its reel script id). Style `lively-comedy-long` (shots 0.8-6 s, mean 3.5 s,
  `hook-first` and `payoff-near-end` with `per_part`). Opt-in rules on there only: `held-frame`
  (primitive `held_frame`, no stretch of a part in one size and angle past 90 s) and `breaks`
  (`breaks_between_parts`: a break at a part's start, every 90-180 s). `shotplan/v1.4` plan
  fields `parts` (start, length, `from_plan`) and `breaks` (`part_id`, `at_s`); the model
  answers `breaks` as part ids. `--reuse PLAN SCRIPT` (MCP `reuse`): the reel's shots go into
  the part as they are, re-addressed by line speaker and text (`director.parts`), the plan
  timed again. Live: the fake long script with a reused reel passes on the first answer
  (`docs/acceptance.md`). Examples: `examples/long/` (13 parts, 262 s), `examples/styles/lively-comedy-long/`.
- **T25 (PR #43, 2026-12-15):** `script/v1.2`: a cast entry may carry `product: {names}`
  (the product the reel shows; in `frame` and not `off_screen` = shown; a line saying a name
  as a whole word = named). Primitives `product_early` (`within_s`=3), `closing_hold`
  (`min_s`=2, last shot `static` or, with `slow_push`, `push_in`), `name_with_picture`; a
  script with no product is never judged. Rules `product-early`, `closing-hold`,
  `name-with-picture` are `opt_in`, on in no style. The three ids left `wanted-checks.yaml`.
- **T24 (PR #41, 2026-12-15):** primitives `loop_match` (a plan loops when its last shot's
  transition is `match_cut`; then the last shot's `size` and `frame` equal the first's) and
  `payoff_near_end` (the last shot showing a silent payoff is among the last `last`=2). A rule
  file may be `opt_in: true` (`off` is a YAML boolean, so not that word): held only in a
  style naming it under `rules` with `params: {}`. `loop-match` and `payoff-near-end` are on
  for `lively-comedy` only (10 rules now); T23's guard: 0 fail of 0 real plans of the week
  with scripts (the one stored copy, T22's sample test run, passes both). Both ids left
  `wanted-checks.yaml`.
- **T23 (PR #39, 2026-12-15):** the web prompt asks for a rule or style tune when a
  primitive can check the idea; such a lesson is run on the week's real plans (`work.stored`,
  T22 copies; scripts now kept too) and dropped when it fails more than 1, the plan ids in
  the reason. Needs for a new primitive: `knowledge/wanted-checks.yaml` (`director.wanted`,
  added once, counted on a repeat, committed `chore(knowledge)`), named in the report and on
  Mondays. Seeded with `product-early`, `closing-hold`, `name-with-picture`,
  `loop-first-last-alike`; the live round added `payoff-near-end`.
- **T22 (PR #38, 2026-12-15):** every `direct` (CLI and MCP, via `api.direct_file`) logs a
  line to `~/.local/state/director/work.jsonl` and keeps its plan in `plans/` (30 days).
  `director learn work [--summary]` (first in the daily run, job `learn-work`, no tools): a
  rule failing the first answer in 3 plans of 7 days asks the model; source `work:<plan id>`.
  Rates a style and work lessons' before/after in `.git/director/work.json`. Live: a `direct`
  of the generic sample from the clone wrote its line (1 answer, passed); `learn work` read
  it (model not asked). Open MCP sessions log only after their `director mcp` restarts.
- **T21 (PR #37, 2026-12-15, his word via the producer):** `director-learn.timer` daily 09:15
  (`Persistent=true`), relinked and restarted. The numbers round has a progress line a style
  (report, `--summary`, Monday message); the daily web round keeps at most 2 and gets the
  topics of the last 7 days' lessons not to repeat. He hears the week on Mondays (kept,
  dropped, rolled back, progress, broken days from `.git/director/days.jsonl`), on other days
  only of a lesson kept or rolled back. Live 2026-12-15 (Tuesday, two runs from the clone):
  each kept one craft note on a new topic (split edits; heightening the game) and sent one
  short message; numbers: 20 reels, 1 from a plan, both styles 0 of 10.
- **T20 (2026-12-12, his "так" to the producer's plan, factory ADR 013):** `--places <file>`
  on `direct` and `check` (MCP `places`, a path): YAML list of `{id, about}`; the abouts go
  into the prompt, so the model picks by meaning. `shotplan/v1.3` shot field `place` (an id);
  rule `places` (primitive `places_from`, per call only) fails a shot without a place or with
  one off the list; a bad file is exit 2. The prompt: one place through a beat unless the
  script moves, a change of place opens wide or full (guidance, not checked). A plan's minor
  is now the lowest that holds its shots (`direct.minor`). Live: sample in the kitchen, a
  winter variant in the cellar, both pass on the first answer (`docs/acceptance.md`).
- **T19 (2026-12-10, his word: heroes walk forward and sideways, not like crabs):** a `moves`
  entry may carry `from` and `to`, place words of the frame (`left center right foreground
  background`, `shotplan/v1.2`); the `moves` rule fails a lone one or two equal; the prompt tells
  a walk to go one way and the exit to continue the entry. Example `walk-in-from-left`.
- **T18 (2026-12-10, his "так"):** `knowledge/craft/walks-and-places.md`: a walk held in one
  wide or full shot, the entry its own beat, cut on the arrival; a time of day or a place sets
  light and mood, not shot sizes. The prompt carries every craft note, so it carries this one.
- **T17 (PR #29, 2026-12-10, his "так"):** `--moves id,id` on `direct` and `check` (MCP
  `moves`): `shotplan/v1.1` shot field `moves` = list of `{who, move}` (`who` a cast id, checked
  against the script; `move` a project movement id). Rule `moves` (primitive `moves_from`)
  per call like `sounds`, never a rule file; a plan with `moves` is stamped `shotplan/v1.1`,
  one without stays `v1`. The prompt says when a movement helps (walk-in opening, head shake
  reaction) and to leave `moves` out without a list. Examples in `examples/moves/`; live run
  in `docs/acceptance.md`. The consumer passes its list in its build step (its task).
- **Next step:** all tasks T01-T15 done. Assembly's T04/T11 take the plans (AC5, the last
  open AC). Then the producer's next needs (scope beyond short vertical: 16:9, long,
  narration) go back through the gates.
  Plans for 002 are not kept here: the consumer makes them again with `hivewood beats` +
  `director direct --avoid angle:overhead,pov --avoid move:crane,orbit --sounds <its ids>`.
  Hivewood work goes in a git worktree from its `origin/main`, never in its live checkout.
