# The take: a drawn reaction, pose by pose

Source: https://www.schoolofmotion.com/blog/how-to-animate-character-takes (a School of Motion tutorial on animating character takes: the four poses, their timing at 24 frames a second, and the double take and the vibrating hold). This note puts the take in shot plan terms for drawn and animated reels.

In a cartoon the reaction is a take: the hero sees, hears or feels something and the body answers. A take has a fixed shape, and a plan that names its parts gives the animator a reaction that reads instead of a face that just changes.

## The four poses

1. **Start.** The hero as they were, just after the thing happened.
2. **Anticipation.** A small move the opposite way to what comes: the head dips, the shoulders rise, the eyes shut. It is also the moment the hero takes the news in.
3. **Accent.** The big move, the most extreme version of the feeling: the head pops up, the eyes fly open. It lasts so briefly that it is felt more than seen.
4. **Settle.** A calmer version of the accent. This is the pose the viewer reads as the hero's new state, so it is the one the shot must hold.

The timing rule: ease slowly into and out of the anticipation, snap into and out of the accent. At 24 frames a second the anticipation takes about 4-6 frames, the accent 1-7, the settle about 7. The whole take runs well under a second.

## Kinds of take

- **Plain take:** the four poses. Enough for most reactions.
- **Side take:** the head turns as well; the anticipation turns it the other way first.
- **Lean-in take:** the hero first moves toward the thing, then the anticipation, then the accent. Good when the hero looks closer before getting it.
- **Double take:** the head turns away as if nothing happened, snaps back, then the accent. The classic "wait, what?".
- **Vibrating hold:** the accent shakes between two nearly equal poses for a moment before the settle. It suits fear and anger.
- **Small takes:** the same shape works for a blink, a head turn or a change of mood: a dip, a small pop, a settle.

## In the plan

- The reaction shot's `action` names the take: what is seen, the kind of take, and the settle pose it ends on ("sees the empty plate; double take; settles frozen, mouth open"). Not "reacts".
- Pick the take by the feeling: a double take for disbelief, a vibrating hold for fright or rage, a lean-in take when the hero has to look first.
- The take itself is under a second, so the shot's `length_s` is mostly the hold on the settle. A comedy reaction of 1.5-2.5 s is a quick take and a long settle, not a slow take.
- Frame it `close` or `medium_close` for a head take; `medium` or `full` for a full-body take, where the whole silhouette must read.
- Keep the camera `static`. The take is the motion; a `push_in` competes with the pop of the accent.
- Put the cut after the settle has been seen, never inside the take. Cutting on the accent loses the new state the viewer was meant to read.
- A hit sound in `sound` lands on the accent, not on the anticipation.

## How takes fail

- No anticipation: the hero jumps straight to the big pose and it reads as a glitch.
- The accent held like a pose: the snap is gone and the reaction looks posed.
- No settle, or a cut before it: the viewer never sees what the hero now feels.
- Every reaction in the reel is the same big take. Save the double take or the vibrating hold for the payoff; small takes carry the rest.
