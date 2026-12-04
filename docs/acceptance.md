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
- **AC4 not shown yet:** the way exists (T07: `direct` from the live clone pulls `main`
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
