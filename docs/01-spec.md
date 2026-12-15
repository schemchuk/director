# 01 — Spec

Status: approved 2026-12-01 (his "так").

What the director does and why. No technology here: that is gate 3.
Source: `BRIEF.md` and the confirmed summary in `docs/00-interview.md`.

## Why

A reel that is all dialogue in one fixed frame is bland, however good the lines are. The
director gives every connected project first-rate, lively direction: each line and each
silent payoff gets its own shot, chosen on purpose. One director serves all the firm's
projects, so a lesson learned on one reel improves every project at once.

## Who uses it

- **Consumer projects** (Hivewood first, then the beekeeper factory): they send a script and
  get a shot plan back, then hand it to `assembly` to render.
- **Agents working in those projects**: they ask for a plan, a check or the list of styles
  without copying any direction knowledge into the project.
- **The producer** (since 2026-12-03, his word): leads the team. The director is built to be
  directed by it; the order of the director's work follows the producer's needs. It may
  change this repo by its gates, and its findings are a learning source.
- **Volodymyr**: he does not approve plans; he reads the platform numbers and asks for
  changes to styles and rules.

## What it does

### F1. Direct: script to shot plan

- Input: a script of one reel (beats, lines with speakers, silent actions), the style
  name, the target length and the format. The consumer's heroes, world and look are passed
  in with the script; the director keeps none of them.
- Output: a `shotplan`, a versioned, engine-agnostic plan written in stage and camera terms
  (never pixels or engine settings). For each shot: order, length, shot size, angle,
  camera move, who is in frame and where, the action, the line if any, sound, and the cut
  or transition into the next shot. For the whole plan: the contract version, the style,
  the length, the format, and a unique id.
- A project may pass the sounds it has; then every sound in the plan is one of them, so
  the assembly finds a file for each.
- A project may pass the movements its heroes have (`walk`, `head_shake`, ...); a shot may
  then name who does which one (`moves`, `shotplan/v1.1`), only from that list.
- A project may pass the places it has (a file, each place an id and one line about it);
  then every shot has a `place` from that list, picked by the script (`shotplan/v1.3`).
- The plan has room for an engine's cost estimate per shot and per reel, left empty while
  only free engines are used.

### F2. Check: rules that block a weak plan

- A plan is checked against the direction rules before it may be rendered. First rules:
  - not the whole reel in one fixed frame;
  - every spoken line has its own shot (a shot may carry a reaction to it too);
  - every silent payoff written in the script is shown in its own shot;
  - shot lengths and cut rhythm fit the chosen style;
  - the total length fits the target within the style's tolerance.
- The check returns pass or fail, and for each failure the rule, the shot and why.
- A failed plan is rewritten and checked again, with no human in the loop. After 3 failed
  rewrites it is not rendered; the consumer gets the plan and the list of failures.
- Rules grow over time; each rule has an example that passes and one that fails.

### F3. Styles: a catalogue

- A style is a named set of direction choices: pace, shot length range, preferred shot
  sizes and moves, how jokes and payoffs are timed, typical transitions.
- A project sets its default style; an episode may pick another.
- First two styles: **lively comedy** (gossip and banter, fast cuts, reaction shots, a
  timed silent payoff) and **action / ad** (high rhythm, dynamic camera, a final packshot
  that shows the result).
- The list of styles with a short description of each can be asked for at any time.

### F4. Updates reach every consumer

- Better knowledge, rules and styles reach every connected project at once, with no work in
  the project.
- A change of the `shotplan` format that could break a consumer comes as a new contract
  version. Old versions keep working until each project moves over in its own task.

### F5. Traceability for the numbers

- Every plan carries its id, style and contract version, so a published reel's platform
  numbers (retention, watch to the end, replays) can be traced back to how it was shot.

### F6. Learns by itself

- Sources: the platform numbers of our own reels (what held the viewer, where the viewer
  left), traced to plans through F5; and the internet (direction craft, short-video trends,
  breakdowns of strong reels).
- A lesson becomes a new or changed rule or style, always with an example that passes and
  one that fails.
- No human approval: a lesson takes effect only if its own tests and all existing examples
  pass. Otherwise it is dropped and logged.
- Every lesson can be rolled back with one command, which restores the previous behaviour
  for every consumer.
- After each round of learning Volodymyr gets a short report: what was learned, from which
  source, what changed, and how to roll it back.

### F7. Grows its own skills

- When a task needs a capability it lacks, the director looks for a skill that provides it.
- A free, openly licensed skill it installs by itself after a safety check of the skill's
  content (no hidden instructions, no secrets sent out, no paid calls), and reports it.
- Anything that costs money or needs an account or a key is never installed by itself. It
  goes to Volodymyr as a proposal: what it is, what for, what it costs (one-off and
  monthly), how it raises quality and income, and how it would be set up.

### F8. Talks to Volodymyr in Telegram

- Learning reports, skill reports and proposals reach him in Telegram as short messages.
- A proposal has "так / ні" buttons; an answer by voice from the phone also counts.
- Nothing waits on him except proposals; a "ні" or no answer means the proposal is not done.

## Acceptance criteria

1. Hivewood reel 002 («Пенальті на педалях», ~17.5 s), directed in the lively comedy style,
   gives a plan where every line has its own shot and the silent payoff (the wife starts
   pedalling, the men secretly switch to football) is shown in its own shots.
2. The check fails the original 002 plan (all dialogue in one fixed frame) and names the
   rules it breaks.
3. A plan for the same script in the action / ad style differs visibly in rhythm and camera
   from the comedy plan, and both pass the check.
4. A rule or style change made in the director shows up in the next plan Hivewood asks
   for, with no change in Hivewood.
5. The same `shotplan` can be handed to `assembly` with no knowledge of which engine will
   render it.
6. Each style and each rule has a written example that passes and one that fails, used by
   the director's tests.
7. A lesson drawn from the internet or the numbers that breaks an existing example does not
   take effect, and the report says why; a lesson that does take effect is rolled back by
   one command and the next plan is as before.
8. A free, openly licensed skill is installed and reported without asking; a skill with a
   hidden instruction or a paid call is refused by the safety check.
9. A paid need produces a Telegram proposal with what, why, cost, benefit and set-up, and
   nothing is bought or installed until he presses "так".
10. Nothing in the director names a hero, world or cast of a consumer project, and nothing
   personal goes into the public repository.

## Non-goals

- Rendering, assets, voices and music: `assembly` and the consumer projects.
- Publishing and collecting platform numbers: `postpilot` and the consumers.
- Writing the script or the lines: the consumer does that (with the brain's words).
- An approval step or a storyboard for a human (only proposals that cost money wait for him).
- Horizontal video for now (the plan must not rule it out). *Longer video: in scope since
  2026-12-15* (his "так" to Hivewood's weekly episode, T27): a vertical story of 4-6 minutes.
- Paid engines and cost tracking for now (the plan leaves room for them).

## Constraints

- Free: everything runs within the Claude subscription, no paid APIs or engines, for the
  next two months at least.
- Public repository: craft only; credited open sources (DirectorSKILL, MIT) are rewritten
  for our needs, not copied whole.
- Built by the brain's gates; tests, CI, docs and decision records like a portfolio project.

## Open for gate 3 (architecture)

- How the director reaches consumers (it should work like the brain does).
- The `shotplan` format and how versions are kept side by side.
- How the check and the rewrite loop run within the subscription.
- When and where learning runs (schedule, machine), how lessons are versioned and rolled
  back, and how skills are checked and installed.
- How the Telegram channel is built and where its secret lives.
- Where `assembly` starts and how its first adapter takes the plan.
