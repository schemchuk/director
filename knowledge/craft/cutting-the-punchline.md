# Cutting around the punchline

Source: https://cinemontage.org/?p=58217 (Roger Nygard, an editor of comedy series, collects the working rules of comedy editors and writers: fast cutting until the viewer needs to know, the sudden stop after motion, not cutting a punchline short, trimming the frames on a hit, and ending on the biggest laugh). This note puts those rules in shot plan terms for short comedy reels and cartoons.

The hooks note covers the opening, the heightening note covers the middle, and the reaction and payoff notes cover the shots that land the joke. This note is about the cuts on either side of the joke. A couple of frames can decide whether a joke lands, and in a planned reel those frames come from the `length_s` of a few shots near the punchline.

## Fast until the viewer must know, then slow

- While the viewer does not yet need to know what happens next, cut fast. Setup shots, the journey to the moment and the shots that show who is where all run short.
- Once the viewer has to see something to get the joke, slow down: the object about to fall, the face about to find out, the plan about to fail. That shot runs longer than the ones around it so it can be read.
- In the plan, the setup shots sit at the short end of the style's range, and the shot just before the punchline runs a little longer. The rhythm then tells the viewer where to look without any words.

## Motion, then a sudden stop

- Impact comes from motion that stops dead. Build movement over a few quick shots (running, grabbing, a whip of the head), then cut to a `static` frame where everything has stopped: a hero frozen, a listener with no expression.
- The stop is the punchline or the reaction to it. Write the `action` of that shot so it opens already still ("sits frozen, fork halfway to the mouth"), not so it slows down gradually.
- A `smash_cut` from the moving shots into the still one makes the stop sharper.

## Do not cut the line short

- A punchline line stays on the speaker's face until its last word is out. Cutting to the reaction a few frames early, to make the edit flow better, loses the laugh. Comedy comes before smooth continuity.
- So the shot that carries the punch line (in its `line_ids`) is the speaker's shot, and the reaction is a new shot after it, not an L-cut that takes the punch word off the speaker.
- Setup lines are different. They can run over a listener or the back of a head, which is also where a weak setup line can be hidden.

## Trim the hit

- A physical hit (a bump, a slap, a door in the face) feels harder when the shot around it is a hair shorter than looks natural, and when its sound is loud and solid. Name the hit sound in `sound` and keep the hit shot short, near the bottom of the style's range.
- A hit that is held too long turns into a picture of a hit and the impact goes out of it.

## Pauses are a choice

- An awkward pause can be the joke: the silence after a wrong answer, a stare that goes on a little too long. Hold it only as long as the point needs, then cut.
- Do not use pauses everywhere. When every shot has a beat of nothing in it, none of the pauses means anything. Plan one or two held pauses per reel and keep the other shots tight.
- Cut habit gaps out of the plan. A shot whose `action` has nothing new happening after the line is done is dead time.

## The setup carries the joke

- If a punchline would not land, look at the setup first. The viewer must already understand who wants what and what is normal before the joke arrives. If they are still working out the situation, they do not laugh.
- One clear shot for each setup fact is better than a clever shot that leaves the viewer puzzled.

## End on the biggest laugh

- The biggest laugh goes last: at the end of the line, the end of the beat and the end of the reel. A laugh buried in the middle of a sentence or the middle of the reel is wasted.
- Stop once the best beat has landed. After the payoff and its reaction, the reel ends (`transition` `end`). An extra shot, a second smaller joke or an explanation after the biggest laugh makes the reel go flat.
- A few strong laughs are worth more than many small ones. It is fine for a short reel to have a stretch with no jokes at all while the tension builds toward the one big one.

## Frame for the body when the body is the joke

- Awkward posture, a slump or a stiff stance is funnier in `medium` or `full`, where the whole body can be read. Save the `close` for the face whose change is the joke.

## How the cuts fail

- Every shot the same length, so the moment the viewer needs to see gets no more time than the setup.
- A cut to the reaction before the punch word, which makes the edit smooth and kills the laugh.
- The stop after motion that drifts instead of snapping still.
- A hit held long enough to lose its impact, or with a weak sound.
- Pauses in every shot.
- Shots after the biggest laugh: a second joke, an explanation or a lingering wide.
- A punchline built on a setup the viewer has not understood.
