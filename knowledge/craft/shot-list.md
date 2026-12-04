# Writing the shot list

Source: rewritten from DirectorSKILL (commit c65ae0d, MIT): shot functions, shot plan
template, pacing math; mapped to the fields of `shotplan/v1`.

## Function first, size second

Every shot does one job for its beat. If you cannot name the job, the shot should not
exist; if it does two, make it two shots.

| Job | Use it for | It fails when |
|---|---|---|
| Establish | where we are, once, when it matters | geography is already clear: it kills pace |
| Relation | two bodies, who has the upper hand | you need a private thought |
| Close | a decision, a fear, a realization | used on every line: it stops meaning anything |
| Insert | an object that carries the story | the object does not matter |
| Reaction | the consequence of a line or act | it repeats what we just saw |
| Reveal | what the viewer knows changes | it was already visible in the last frame |
| Point of view | whose eyes we are in | no look before it says whose |

## Fields, one shot at a time

- `beat_id`: the beat this shot serves. Every beat has at least one shot; the turn beat
  may have the most.
- `start_s`, `length_s`: shots follow each other with no gaps or overlaps and add up to
  the script's length.
- `size`: one rung of the ladder `extreme_wide`, `wide`, `full`, `medium`,
  `medium_close`, `close`, `extreme_close`; `insert` for an object or a hand.
- `angle`: `eye` by default; `low` for power or threat, `high` for the small or
  judged, `over_shoulder` for confrontation, `pov` only after a look, `dutch` at most
  once a reel, `overhead` for a pattern or a plan.
- `move`: one move or `static`, never two in one shot. A move must earn something: a
  `push_in` promises a change in the face, so something must change during it.
- `frame`: who is in it and where (`left`, `center`, `right`; near or far in depth).
- `action`: what happens, from a start state to a named end state ("she drops the
  spoon; it ends still on the floor", not "she is shocked").
- `line_ids`, `action_ids`: the lines spoken and the silent actions shown here, by id.
- `sound`: what carries over the cut or what is missing on purpose.
- `transition`: how the shot leaves; `cut` by default, the last shot `end`.

## Pacing math

1. Shots needed ≈ length ÷ the style's average shot length (lively comedy about 2 s,
   action ad about 1.2 s).
2. Keep one anchor shot at 2-3 times the average: in a comedy it is the payoff or its
   reaction. Keep one very short shot for contrast.
3. Most shots sit below the average; a few long ones pull it up. Never three cuts of the
   same length in a row: the reel starts to tick like a metronome.

## Read the plan before handing it over

- Read only the `action` fields top to bottom: they should tell the story alone.
- Each end state leads into the next shot's start, or the cut is doing work you can name.
- Count the moving shots: when most shots move, moves stop meaning anything.
- The reel has an entry the viewer can orient in and an exit to leave on.
