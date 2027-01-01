# 03 — Tasks

Status: approved ("так" 2026-12-04, gate 4 closed; H2 given the same day). Source: `docs/02-architecture.md`, ADRs 001-009.
One task = one branch `feat/<id>-<slug>` = one PR under ~400 changed non-test lines.
Tests never call Claude, Telegram or the web: fake runners and recorded answers.
Spec acceptance criteria are marked AC1..AC10. The schema `findings/v1` is already in
`schema/` (ADR 010); T02 adds its loader next to the other two.

## Order

T01 -> T02 -> T03 -> T04 -> T05 -> T06 -> T07 -> T08 -> T09 -> T10 -> T11 -> T12 -> T13 -> T14 -> T15 (then T15b, T16 done; T17, T18 approved 2026-12-10).
T21 -> T22 -> T23: daily learning (his word 2026-12-15, from the producer); T21 needs
Hivewood T65 and producer T36 for its numbers, not for its web round.
H1 (bot token) is needed before T12. `assembly` starts its own interview after T07.
Checked against the producer's needs (its `docs/03-tasks.md`, "What the producer needs",
2026-12-04): T01-T06 first (plans for Hivewood reels), web learning (T10) after them; T11
reads the same `stats/v1` files as the producer.

## Tasks

### T01 — Project skeleton and CI
- `pyproject.toml` (Python 3.12, uv), package `src/director/`, CLI `director --version`,
  ruff, mypy strict, pytest, pre-commit, MIT `LICENSE`, `NOTICE` crediting DirectorSKILL, README (what, why, status).
- GitHub Actions: lint, types, tests, gitleaks. Needs his OK before merge (workflow file).
- The brain's leak guard on his words is off by his choice (brain, 2026-12-02); secrets are
  guarded by gitleaks. `brain` is pinned in T06, the first task that calls a model.
- **Done when:** CI is green on the PR; `uv run director --version` works.

### T02 — Contracts `script/v1` and `shotplan/v1` (ADR 002)
- `schema/script.v1.json`, `schema/shotplan.v1.json`; `director.contracts`: load, validate,
  pick by major; a generic sample script and plan (no consumer's heroes).
- Beat, shot and plan ids are the ones `stats/v1` timelines carry (producer ADR 011), so
  numbers join to a plan without names or lines.
- `director validate script|plan <file>`.
- **Tests:** samples pass; missing ids, a shot pointing at an unknown line, a wrong major
  fail with a clear message.

### T03 — Check engine and the first rules (ADR 004)
- Primitives `min_shots`, `line_has_shot`, `payoff_has_shot`, `total_length`,
  `hook_first` (the first shot shows the hook beat and starts at 0 s); rules in
  `knowledge/rules/*.yaml`; examples `examples/rules/<rule>/{pass,fail}/`.
- `director check <plan> --script <script>`: pass/fail, per failure rule, shot, why.
- **Tests:** every rule's pass examples pass and fail examples fail; a one-frame dialogue
  plan fails `min_shots` and `line_has_shot` (the shape of AC2).

### T04 — Styles catalogue (spec F3)
- `knowledge/styles/lively-comedy.yaml`, `action-ad.yaml`: pace, shot length range, sizes,
  moves, payoff timing, transitions; primitives `shot_length_range`, `cut_rhythm` with
  per-style parameters; `director styles` lists them.
- **Tests:** style examples pass and fail as written; the same plan can pass one style and
  fail the other (base for AC3, AC6).

### T05 — Craft knowledge
- `knowledge/craft/*.md`: direction craft for short vertical cartoons, rewritten from
  DirectorSKILL (credited in `NOTICE`), plus notes on hooks, reaction shots and silent
  payoffs. Opening guidance from `yt-script` and shot-list guidance from
  `cinematic-director` (both MIT, text only, credited), as the producer's team plan asks. Only what the direct prompt needs; no consumer's world.
- **Done when:** each file is linked from the direct prompt in T06; no consumer's heroes or world.

### T06 — Direct: script to checked plan (spec F1, F2)
- Prompt `prompts/direct.md` + answer schema; `director direct <script> --style <s>
  --contract v1` through `brain.claude` (`brain` pinned to a commit here); check; failures go back to the model; at most 3
  rewrites; then the plan and its failure list. Plan id, style, contract in the output.
- **Tests (fake runner):** a good first answer passes at once; a bad one is rewritten and
  passes; three bad ones end with failures and no "ok".
- **Live smoke (by hand, not CI):** the generic sample in both styles.

### T07 — Live clone (ADR 005)
- `~/.local/share/director`, always on `main`; `director` pulls (rebase) before `direct`
  when run from it; refuses to write when not on `main`. `docs/consumers.md`: how a project
  calls the CLI and pins the contract major.
- **Done when:** a call from another folder uses the clone; a test proves the "not on main"
  refusal.

### T08 — Claude Code plugin and MCP tools (ADR 005)
- `plugin/` with a skill "direct a reel" and an MCP server with tools `direct`, `check`,
  `styles`, `lessons`, running from the live clone; installed for his user.
- **Tests:** each tool on the generic sample (fake runner). **Done when:** a session in
  another project lists the styles.

### T09 — Lessons: apply, test, keep or drop, roll back (ADR 006)
- Lesson format (what changes in `knowledge/` and `examples/`, source, reason); `director
  lessons apply|list|rollback <id>`: apply one, run the suite, commit and push or drop and
  log. Touching anything outside `knowledge/` and `examples/` is refused.
- **Tests:** a good lesson is kept as one commit; a lesson that breaks an old example is
  dropped; rollback restores the previous verdict (AC7); a lesson touching `src/` is refused.

### T10 — Learn from the web (spec F6)
- Prompt `prompts/learn-web.md`: `claude -p` with only web search and fetch, returns
  candidate lessons with source URLs; each goes through T09; a report text is written.
- **Tests (recorded answers):** candidates become kept or dropped lessons; report lists both
  with sources and rollback commands.

### T11 — Learn from platform numbers (spec F5, F6)
- Reader for `stats/v1` and `v1.1` files (schema copied from the producer, pinned like
  `findings/v1`; paths from the producer's `config/projects.toml`), joined to plans by plan id; no lesson below 10 reels per style; numbers summary goes into
  the learn prompt.
- Also reads the producer's `findings/v1` files (ADR 010, `schema/findings.v1.json`,
  added 2026-12-03): each finding is a candidate for a lesson, joined to its plan by id.
- **Tests:** join by id; below the sample size no numbers lesson is made.

### T12 — Director bot (ADR 008)
- Telegram bot on the brain package's client: owner only; `send report`, `send proposal`
  with "так / ні"; voice answers transcribed and read as yes, no or a question; open
  proposals expire after 7 days as "no"; systemd user service in `deploy/`.
- **Tests:** fake Telegram: buttons, voice "так", expiry, foreign chat ignored.
- **Needs:** H1.

### T13 — Weekly learning timer
- `director learn` runs T11 then T10, sends the report through T12; systemd user timer
  (weekly, catch-up after sleep) in `deploy/`.
- **Done when:** a manual run on his machine sends a real report; the timer is listed.

### T14 — Skills: find, check, vendor, propose (ADR 007)
- `director skills find|add|list`: license allowlist (MIT, Apache-2.0, BSD, CC0), pin to a
  commit, static scan (scripts, network calls, secrets, install hooks), model review for
  hidden instructions, copy to `plugin/skills/vendor/<name>/`, line in
  `skills.lock.yaml`, report; paid, account or key needs become a T12 proposal.
- **Tests:** a clean MIT skill is vendored (AC8); one with a hidden instruction or a paid
  call is refused; a paid need makes a proposal and installs nothing (AC9).

### T15 — Acceptance on Hivewood reel 002
- From Hivewood's side (its own task there): its 002 script as `script/v1`, kept in
  Hivewood. Here: run `direct` in both styles and `check` on the old one-frame plan;
  record the result in `docs/acceptance.md` (no hero names in this repo). Hivewood's
  `stats/v1` export fills its plan id field from the plan (its task).
- **Done when:** AC1, AC2, AC3, AC4, AC5 hold; the result is in the doc.

### T15b — Lines that fit their shots (his "так" 2026-12-04, from T15)
- `script/v1.1`: optional line `length_s` (how long the voiced line takes). Rule `line-fits`
  (tolerance 0.1): the shots carrying a line run at least that long; a line longer than the
  style's shot may run over consecutive shots carrying no other line. Prompt told.
- **Done when:** pass and fail examples; reel 002 with its voiced lengths, directed again
  from the live clone with no change in the consumer after its own task, passes (AC4).

### T16 — Sounds the project has (his "так" 2026-12-05, from assembly's check)
- `direct` and `check` take `--sounds id,id` (repeatable; MCP `sounds`): the project's
  sound ids. The prompt gets the list; each shot's `sound` is one id from it or empty.
  Primitive `sounds_from`, added per call like `avoid`: a `sound` whose id (lower case, each
  run of other characters a `-`, assembly's rule) is not in the list fails. Without
  `--sounds` nothing changes. The project passes its list (its own task).
- **Done when:** pass and fail examples; reel 002 directed with the consumer's sound list
  passes, every plan sound names one of its sounds.

### T17 — Movements the project has (from the drawn-art track, assembly#16, director#27)
- Approved (his "так" 2026-12-10). The consumer's heroes gain movements beyond the five poses
  (`walk`, `wave`, `sit`, `carry`, `look_around`, `hands_on_hips`, `head_shake`), and a hero
  may cross the frame in a shot. The director learns what the project can show the way it
  learned the project's sounds (T16): the project passes the list.
- `shotplan/v1.1`: an optional `moves` on a shot, a list of `{who, move}` (a cast id and a
  movement id); old readers skip it (a new minor, ADR 002).
- `direct` and `check` take `--moves id,id` (repeatable; MCP `moves`): the project's movement
  ids. The prompt gets the list and says when a movement helps (a walk-in as the opening
  shot, a head shake as a reaction, never a movement the list lacks). Primitive `moves_from`,
  added per call like `sounds_from`: a `moves` entry whose id is not in the list fails.
  Without `--moves` nothing changes.
- **Done when:** pass and fail examples; a script directed with the list returns a plan
  whose `moves` all come from it; the generic samples stay valid; the old plans still pass.

### T18 — Craft note: walks and places
- **Done** (2026-12-10, `feat/T18-walks-and-places`).
- Approved (his "так" 2026-12-10). `knowledge/craft/walks-and-places.md` in `shotplan/v1` terms:
  hold a walk across the frame in one wide or full shot, cut on the arrival, give the
  entry its own beat; a time of day or a place named in the script `context` sets light and
  mood, the shot sizes stay the same. Credits as the other notes; under 6000 chars.
- **Done when:** the craft tests pass (credited, short, only contract words in backticks)
  and the prompt carries the note.

### T19 — A walk has a direction (from the drawn-art track, his word 2026-12-10)
- His word: the heroes walk forward, back, left and right, never sideways like crabs; the
  consumer's heroes get side and back views (assembly T20, hivewood T53), and a walk must say
  which way it goes.
- `shotplan/v1.2`: a `moves` entry may carry `from` and `to`, two place words of the frame
  (`left`, `center`, `right`, `foreground`, `background`; never `off_screen`). The `moves`
  rule fails one without the other and two equal ones; the prompt says a walk that goes
  somewhere has both, goes one way, and leaves the way it entered.
- **Done when:** pass example with a direction, the fail cases, a plan with directions is
  `shotplan/v1.2`, old plans pass.

### T20 — Places the project has: a place per shot (from the producer, factory ADR 013)
- Approved (his "так" 2026-12-12 to the producer's plan for the beekeeper factory, its spec F8
  and ADR 013: "режисер хай підбирає локацію згідно сценарію"). The factory's episodes no longer
  name a location: the director picks one per shot from the project's catalogue, the way it
  takes the project's sounds (T16) and movements (T17). Hivewood may use it later.
- `shotplan/v1.3`: an optional `place` on a shot, a place id; old readers skip it (a new
  minor, ADR 002).
- `direct` and `check` take `--places <file>` (MCP `places`): a YAML list of `{id, about}`, the
  `about` a one-line description the prompt carries, so the model picks by meaning (a winter
  script goes to the wintering cellar). Primitive `places_from`: with the list, every shot has
  a `place` from it; an unknown id or a missing place fails. The prompt: keep one place through
  a beat unless the script moves; a change of place opens on a wide or full shot. Without
  `--places` nothing changes.
- **Done when:** pass and fail examples; a script directed with a list returns a plan whose
  every shot has a listed place; the generic samples and old plans stay valid.

### T21 — Learn every day (his word 2026-12-15, from the producer)
- **Why:** "режисер почуває себе як у тещі на іменинах: робить вигляд роботи, нічого не
  вчиться ... наріж йому щоденних задач". The producer checked (2026-12-15): learning runs on
  Mondays only; in three weeks 6 lessons, all craft notes, 0 rules, 0 style changes; the
  numbers round never asked the model ("17 reels read, 0 made from a plan"). Two causes are
  outside: Hivewood writes `plan_id: null` though every reel since 013 has a plan (Hivewood
  T65), and the producer's findings come at 09:30, half an hour after the director learned
  (producer T36: findings daily 08:30).
- **Change:** `director-learn.timer` runs daily at 09:15 (`Persistent=true`). Numbers round
  every day; the summary carries one progress line per style ("lively-comedy: 4 of 10 reels
  with a plan and a curve"), so a wait shows instead of a bare zero. Web round every day, at
  most 2 lessons; its input gets the topics of the last 7 days' lessons and the prompt says
  not to repeat one. He hears of it on Mondays (the week: kept, dropped, rolled back, the
  progress lines) and on other days only when a lesson was kept or rolled back, one short
  message.
- **Done when:** the timer is daily; a weekday live run with nothing kept sends nothing; the
  summary shows the progress line.
- **Tests:** progress line from fixture stats; the past-topics input; when he hears of it
  (Monday, a kept lesson, a quiet day).

### T22 — Learn from its own work every day
- **Why:** the director makes a plan for Hivewood every day and for the factory's releases,
  and forgets each one: which rules failed, how many answers it took. That is a daily source
  that needs no YouTube numbers.
- **Change:** every `direct` (CLI and MCP) appends one line to
  `~/.local/state/director/work.jsonl`: time, plan id, script id, style, the consumer's folder,
  answers used, the rules failed on each answer, flags (`avoid`, `moves`, `places`, `sounds`),
  passed or not; the final plan is copied to `~/.local/state/director/plans/` (30 days kept).
  New round `director learn work` (first in the daily run): the last 7 days' lines; a rule that
  failed the first answer in at least 3 plans is a candidate lesson (a craft note or a style
  tune that teaches the prompt to meet it), source `work:<plan_id>`, through `lessons.apply`.
  The daily summary has the first-answer pass rate per style, yesterday and the 7 days, kept in
  `.git/director/work.json`; a lesson's report shows the rate before it and 7 days after.
- **Done when:** a live `direct` writes its line; a live round reads the week's work.
- **Tests:** log line from a fake run (pass on the first answer, pass on the third, fail);
  the 3-of-7 threshold; source `work:` accepted, an unknown plan id refused.

### T23 — A note that could be a check becomes one, or a request for one
- **Why:** three weeks of lessons only ever made prose. The web round said twice that a lesson
  needs a check no primitive has (`product_early`; first and last shot alike in a loop) and the
  need stayed in a report nobody reads.
- **Change:** the web round's prompt asks first whether a lesson fits an existing primitive;
  if so it writes a rule or a style tune with its pass and fail example, not a note. A rule is
  kept only when at most 1 of the last 7 days' real plans (T22's copies) fails it, so a new
  rule tightens without sending the consumers' daily builds into extra rewrites (Claude's
  limit, Hivewood 2026-12-12). A need for a new primitive goes to
  `knowledge/wanted-checks.yaml` (id, what it checks, source, first asked, times asked); the
  Monday message names the new ones; the producer reads the file and writes the task here.
- **Done when:** the file holds the two needs already named; a live round keeps a rule or says
  which plan it would break.
- **Tests:** a rule failing 2 of 7 stored plans is dropped with their ids; a wanted check is
  added once and counted on a repeat; the file's format is checked.

## His steps

- **H1:** a new bot in BotFather (name "режисер"), token into `.env` (guide with a link at
  T12).
- **H2:** OK in chat to merge T01 (it adds `.github/workflows/`).

### T24 — Two checks the comedy reels asked for: the loop and the payoff at the end (from the producer, 2026-12-15)
- **Why:** `knowledge/wanted-checks.yaml` (T23) holds two needs of the comedy style that no
  primitive meets, read by the producer's weekly block "Режисер" (producer T36):
  `loop-first-last-alike` (asked 2026-12-14) and `payoff-near-end` (2026-12-15). Hivewood and
  the factory both make looping comedy reels daily, so a lesson about either stays prose.
- **Change:** two primitives in `director.check`: `loop_match` (in a plan marked to loop, the
  last shot's `size` and framing equal the first shot's) and `payoff_near_end` (the shot that
  shows the silent payoff is among the last `n` shots; only its reaction and the end follow).
  One rule each in `knowledge/rules/` with a pass and a fail example, switched on for
  `lively-comedy` only if at most 1 of the last 7 days' real plans fails it (T23's guard);
  otherwise the rule file stays off and the report names the plans. The two entries leave
  `wanted-checks.yaml` when their rule is kept.
- **Done when:** both primitives tested; the live round on the week's stored plans says how many
  fail each; the producer's next weekly block no longer lists them as new.
- **Tests:** `tests/test_check.py`: loop match and mismatch, payoff last, payoff followed by
  only a reaction, payoff with two shots after it; the wanted file loses the two ids.

### T25 — Three checks for a reel that shows a product (from the producer, 2026-12-15)
- **Why:** the first web round (2026-12-05, Google Ads' guide to video ads) asked for
  `product-early`, `closing-hold` and `name-with-picture`; they wait in
  `knowledge/wanted-checks.yaml` with no task. They matter for a style whose reel shows a
  product (the factory's, when it promotes), not for `lively-comedy`.
- **Change:** three primitives (the product's shot starts within the first `n` seconds; the last
  shot runs at least `n` seconds and is static or a slow push; a shot whose line names the
  product shows it), driven by a script marker for the product; rules exist but are off in
  every style until a style that shows a product asks for them.
- **Done when:** the primitives are tested; the three ids leave the wanted file.
- **Tests:** pass and fail per primitive; a script without a product marker is never failed.
- **Order:** after T24.

### T28 — Every request to him is a question with the answers that work (his word 2026-12-17)
- **Why:** "коли боту будь-якому з суміжних проектів потребується дія від мене, нехай він
  чітко визначає питання і дає варіанти відповідей, які його влаштують". The producer did it
  in its bot (producer T44). Here only proposals had buttons ("так / ні"); the bot's "reply to
  the one you mean", "say yes or no" and a session's question sent as a report came as plain
  text.
- **Change:** proposals keep "так / ні". `bot.ask` (CLI `director ask`): context lines, the
  last line the question ending with "?", 2-4 different answers of up to 40 characters, one a
  button a row; what 7 days of silence mean is one of them or "без відповіді". A vague
  question is refused before it is sent. A report that ends in a question is refused (ask
  instead). Free text with 2-4 proposals open asks "about which one?" with their titles as
  buttons; "say yes or no" and an open proposal's question answered by the model carry the
  proposal's buttons again. His button or reply is kept as the answer (`director bot
  proposals <id>`).
- **Accept:** a vague question (no "?", one answer or five, two alike, a label over 40,
  silence outside the answers) is not sent; his button closes the question with its answer.
- **Tests:** `tests/test_bot.py`. No network.

### T29 — Without project sounds, a shot's `sound` is English (from the producer, 2026-12-23)
- **Why:** Hivewood's T76 (2026-12-20) stopped passing `--sounds`: any sound, made by
  ElevenLabs from its words. The prompt said nothing of language, so the plans of 023-025 wrote
  `sound` in the script's Ukrainian ("тріск полум'я"). Assembly's id keeps `[a-z0-9]` only, a
  Cyrillic text gave the id `''`, every assembly render of the three days failed and fell back
  to Hivewood's own render with no music bed.
- **Change:** the prompt asks for `sound` in a few plain English words whatever the script's
  language. Every call without `sounds` carries the rule `sounds_english`: a shot's `sound` is
  ASCII and gives an id, else the model rewrites the plan as for any failed rule.
- **Accept:** the real 025 plan fails `check` on six shots by name; an English sound passes;
  with `--sounds` only the old `sounds` rule holds.
- **Tests:** `tests/test_direct.py`, `tests/test_check.py` (rule count). No network.

### T27 — A long episode: a plan of 4-6 minutes that tells one story (from the producer, his "так" 2026-12-15)
- **Why:** Hivewood's Sunday episode (Hivewood T67-T68) tells the week's whole story, 4-6
  minutes, vertical: his word "Головне, щоб збірка вже несла якийсь смисл і доносила до
  глядача цілісну історію з розкриттям характерів героїв." The director plans 10-60 s reels
  only; a long script today would come back as one reel's rhythm stretched, or be refused.
  Long videos are where the money is (the producer's T41: a Shorts view is worth 3-14 % of a
  long one).
- **Change:** `script/v1` may carry `parts` (opening, the moments, bridges, finale, each with
  its lines); a new style `lively-comedy-long` or a length mode of `lively-comedy`: a plan of
  4-6 minutes keeps each part's own hook and payoff, gives the bridges calmer shots that show
  why a hero acts (reaction and close-ups on the one who decides), changes the place only
  between parts, and marks a natural break every 1.5-3 minutes (where mid-roll ads may go
  later, never in the middle of a line or a joke). The checks of the short style hold per part;
  new: a part longer than 90 s without a change of size or angle fails; a moment kept from a
  reel keeps its plan from that reel when one is given (`reuse`).
- **Done when:** a long fake script of six moments, bridges and a finale gets a passing plan
  within three answers; a reel's stored plan is reused inside it; `shotplan/v1.x` stays valid
  for Hivewood's assembly.
- **Tests:** `tests/test_check.py` (a long part without a change fails; breaks fall between
  parts), `tests/test_direct.py` (parts in, a plan with parts and breaks out; reuse of a stored
  plan). No network.

### T26 — The brain's free fallback takes jobs with tools too (his word 2026-12-15)
- **Why:** the brain's T21 (brain PR #32): FreeLLMAPI now takes over jobs with tools too (write, WebSearch, WebFetch), when Claude is at its limit or logged out; his word 2026-12-15 «впровадити для всіх неуків в суміжних проектах».
- **Change:** the pinned brain moves from d27a319 to b6da77d (`pyproject.toml`, `uv.lock`). Its web learning (`learn-web`, `skill-find`) stops failing on the limit.
- **Accept:** the full suite passes on the new brain; the next job that meets Claude's limit goes on (trace in `~/.local/state/brain/fallback.jsonl`, `"path": "claude"`).
- **Tests:** the suite itself (no network).

### T30 — Voice answers are heard by TinyASR (from the brain, its T24, 2027-01-01)
- **Why:** the brain's voice runner moved from Whisper to TinyASR (its ADR 016): about a second
  and 130 MB a note instead of up to 5 GB. This bot used the same class.
- **Change:** the pinned brain moves from b6da77d to 18642a7; `director-bot` takes `TinyAsr`.
- **Accept:** the full suite passes on the new brain; a voice answer to a proposal is heard.
- **Tests:** the suite itself (no network; the runner's own tests are in the brain).
