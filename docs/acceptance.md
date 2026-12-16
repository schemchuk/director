# Acceptance on the first consumer's reel 002 (T15)

Run 2026-12-04 from the dev checkout (branch `feat/T15-acceptance`). The script is the
consumer's `script/v1` of reel 002 (its task T29: `beats` job, lines copied verbatim), kept in
the consumer's repo; plans and script stay out of this repo (spec AC10). Here: numbers and
verdicts only.

The script: 5 beats (hook, setup, turn, build, payoff), 6 lines, 9 silent actions, 2 of them
the payoff (the men secretly switch to football; the wife pedals with her back to the
screen), target 14 s (the consumer's estimate), 9:16.

Both plans were asked with `--avoid angle:overhead,pov --avoid move:crane,orbit` (what
assembly's 2D v1 cannot render, its ADR 005), and neither uses them.

## Results

| | lively-comedy | action-ad | old one-frame plan |
|---|---|---|---|
| answers | 1 | 1 | (built by hand) |
| check | pass, 8 rules | pass, 8 rules | **fail**, 12 failures |
| shots | 11 | 12 | 1 |
| shot length, mean (min-max) | 1.27 s (0.9-1.7) | 1.17 s (0.5-1.6) | 17.5 s |
| lines per shot | 0 or 1 | 0 or 1 | 6 |
| payoff actions | each in its own shot, no lines | each in its own shot, no lines | in no shot |
| moves | static 8, handheld 2, whip_pan 1 | push_in 3, handheld 3, static 2, dolly, zoom, truck, whip_pan | static |
| angles | eye 8, low 3 | eye 7, low 4, high 1 | eye |
| transitions | cut 8, jump_cut, smash_cut, end | cut 8, smash_cut 2, whip, end | end |

The old plan fails `line-has-shot` (each of the 6 lines), `not-one-frame`, `payoff-has-shot`
(both payoff actions), `total-length`, `lively-comedy/shot-length` and
`lively-comedy/cut-rhythm`.

## Criteria

- **AC1 holds by the rules:** every line has its own shot, the silent payoff is shown in
  shots of its own. But see "Timing" below: the plan cannot be rendered as timed.
- **AC2 holds:** the one-frame plan fails and the check names 12 failures under 6 rules.
- **AC3 holds for the camera, barely for the rhythm:** action-ad moves the camera in 10 of
  12 shots against 3 of 11, with more low and high angles; mean shot length is close
  (1.17 s against 1.27 s), because both are squeezed into 14 s.
- **AC4 not shown yet** (shown in the second run below): the way exists (T07: `direct` from the live clone pulls `main`
  first), but no rule change has gone through it to the consumer yet. The timing fix below
  is the natural first one.
- **AC5 open:** the plans hold only stage and camera terms (sizes, angles, moves, frame by
  cast id and place) and validate as `shotplan/v1`; the proof is assembly's own check (its
  T04) and render (its T11).

## Timing: what is wrong

The director does not know how long a line takes to say. The script gives only the
consumer's estimate (14 s); the voiced reel runs 17.5 s, speech alone 14.66 s. So every
line shot is about half its line: the planned shots for the six lines run 0.8-1.7 s, the
voiced lines 1.8-3.03 s. Assembly stretches shots to the audio and fails a plan stretched
over 15% (its architecture, timing), so both plans would fail there.

Proposed fix (needs his word, two repos):

1. Director: `script/v1.1` adds an optional `length_s` to a line (a minor: old readers skip
   it); the prompt is told it; a rule `line-fits` fails a plan whose shots carrying a line
   run shorter than the line (within a tolerance).
2. Consumer: `beats` fills each line's `length_s` and `target.length_s` from its timeline
   when the episode is voiced, else leaves them out.
3. Then the consumer runs `direct` again with no change of its own: that is AC4.

## Second run, with voiced lengths (T15b, consumer T29b)

Same day. The consumer's `beats` now reads its timeline: `script/v1.1`, each line's
`length_s`, target 17.5 s. Run from the **live clone** (`main` at 8791f28, the rule
`line-fits` merged there), with no change in the consumer between its T29b and this run.

| | lively-comedy | action-ad |
|---|---|---|
| answers | 1 | 1 |
| check | pass, 9 rules | pass, 9 rules |
| shots | 9 | 14 |
| shot length, mean (min-max) | 1.94 s (0.8-2.8) | 1.25 s (0.5-1.8) |
| line shots against voiced lines | 92-100% | 96-100% |
| payoff actions | each in its own silent shot | each in its own silent shot |
| moves | static 5, push_in 2, handheld 2 | push_in 4, handheld 4, truck 2, static 2, dolly, whip_pan |

- **AC1 holds**, and now as timed: no line shot is shorter than its line by more than 8%,
  inside assembly's 15% stretch.
- **AC3 holds:** the rhythm differs (mean shot 1.94 s against 1.25 s, 9 shots against 14)
  as well as the camera.
- **AC4 holds:** the rule `line-fits` merged on the director's `main` and the next plans
  from the live clone carry it; the consumer changed nothing for that.
- **AC5 open** until assembly checks and renders a plan (its T04, T11).

Found on the way: two `direct` calls at once both pulled the live clone and the second git
failed (the run went on, with a warning). Fixed: one pull at a time under a lock.

## T16: sounds the project has (2026-12-05)

Reel 002's script from the consumer's `beats` (v1.1, voiced lengths), directed from the
task branch with `--avoid angle:overhead,pov --avoid move:crane,orbit` and `--sounds` set to
the consumer's nine sound ids. Both styles pass on the first answer; every plan sound is one
of the nine, so the assembly finds a file for each: comedy 8 shots, sounds `creak`, `pop`;
ad 13 shots, sounds `creak`, `pop`, `whistle`. Without `--sounds` plans are as before.

## Issue #24: a tail after each line (2026-12-05)

The consumer's daily render found assembly refusing reel 002's plan at timing: 20.27 s
against 17.5 s. `line-fits` let a line shot run 10% short of its line and kept no tail, while
assembly never cuts speech and gives a shot at least its lines, 0.25 s between two of them
and 0.25 s after the last. Now `line-fits` asks exactly that (`breath_s`, `tail_s`, no
undershoot); the prompt gives the line shots what they need first and the silent shots
the rest. Speech sets its own pace: `shot_length_range` lets a line shot hold its line past
the style's longest shot, and `cut_rhythm` leaves the time a line needs beyond the mean out
of the mean (otherwise reel 002 has no action-ad plan: its lines and tails take 16.2 s
of 17.5).

The old 002 plan now fails `line-fits` on the same six shots the issue names. Directed again
with `--avoid` and the nine `--sounds`: both styles pass (comedy 7 shots, ad 8), and
assembly's own `timing.build` over the consumer's assets takes both at 17.6 s (frame
rounding, +0.017 s on five line shots), the old plan still refused.

## T17: movements (2026-12-10)

The sample script directed in `lively-comedy` with `--moves walk,wave,head_shake`: passes on
the first answer, contract `shotplan/v1.1`, one `moves` entry (`b`, `head_shake`, a reaction
shot), none outside the list. Without `--moves` the plan stays `shotplan/v1` and carries no
`moves`; the sample plan and the old plans still pass.

## T20: places (2026-12-12)

A places file of four generic places (`kitchen`, `hallway`, `balcony`, `cellar` "used in
winter"). The sample script directed in `lively-comedy` with `--places`: passes on the first
answer, contract `shotplan/v1.3`, all six shots in `kitchen` (the script's context names a
kitchen). The same script with its context changed to "deep winter, down under the house with
the jars" and no place named: passes on the first answer, all six shots in `cellar`. Without
`--places` the plan carries no `place` and keeps its old minor; the sample plan and the old
plans still pass.

## T27: a long episode (2026-12-16)

The fake long script `examples/long/script.json` (opening, six moments, five bridges, a
finale; 260 s, generic cast) directed in `lively-comedy-long` with `--reuse` of the reel plan
`examples/long/reel-002.plan.json` for moment `m2`, real model, dev checkout: passes on the
first answer, `shotplan/v1.4`, 94 shots, 256 s, 13 parts with their starts and lengths, one
break before `m4` at 132 s (a part's start), `m2` holding the reel's six shots as they are
(`from_plan` set). Without `parts` a plan keeps its old minor; the sample and old plans still
pass.
