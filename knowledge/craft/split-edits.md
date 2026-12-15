# Split edits: sound that crosses the cut

Source: https://vimeo.com/blog/post/guide-to-film-cuts (a Vimeo guide to J-cuts and L-cuts: what they are and where editors use them, in dialogue, scene changes, montages, openings and closings). This note puts split edits in shot plan terms for short vertical reels.

In a plain cut the picture and the sound change at the same frame. In a split edit they change at different moments. In a **J-cut** the sound of the next shot starts while the picture of the current one is still on screen, so the viewer hears what is coming before seeing it. In an **L-cut** the sound of the current shot runs on over the start of the next picture, so the moment lingers after the picture has moved on. A reel where every cut lands with its sound feels mechanical, one block after another. Split edits hide the joins and point the viewer forward or keep them in the moment.

## When to use which

- **The reaction under the line (L-cut).** The speaker starts the line on screen, and the cut goes to the listener while the words still run. The viewer hears the line and sees what it does at once. This is the main use in banter.
- **A new place, a new speaker (J-cut).** The sound of the next shot arrives first: a voice from off screen, a doorbell, a kettle, traffic. The viewer turns toward it, and the cut answers the question the sound asked. It also softens a jump from a quiet room to a loud one.
- **The opening (J-cut).** A sound or a voice can start the very first frame and pull the viewer in before the picture has explained anything. It suits a hook whose question is a sound (a crash, a scream, a ring).
- **A run of pictures under one sound (L-cut).** One line, voice or music bed carries over a quick series of shots. The shots can then cut fast without the reel falling apart, which is how many ads hold their middle together.
- **The close (L-cut).** The last sound is held a little after the last picture lands, to let the last feeling last. In an ad the voice that names the product may finish over the packshot.
- **Mixing them.** One scene can use both: L-cuts for the back and forth, one J-cut for the person who walks in or the moment that turns.

## In the plan

- Write the split in the `sound` field of the shot it reaches into. For a J-cut, the earlier shot's `sound` names the coming sound ("the doorbell from the next shot starts here"). For an L-cut, the later shot's `sound` names what carries over ("the end of the line runs on over this face").
- A line still belongs to one shot: the one where it is spoken, listed in that shot's `line_ids`, and that shot still runs the whole line. The split only lets the first or last words reach a moment into the neighbour. Keep the overlap short, a fraction of a second up to about a second; a longer overlap is a voice over, and the line should then sit in the listener's shot.
- The `transition` stays `cut`. A split edit is a cut with the sound moved, not a dissolve.
- Cut to the listener on an L-cut only when their face shows a change (see the reaction note). A listener who just listens is dead air with sound on it.
- A J-cut needs a sound the viewer can place. A voice they know, a sound the next shot shows the source of. Give the next shot the source in its `action` or `frame`.
- Lead the reel in with a J-cut only if the first shot still starts at 0 s and shows the hook; the sound is part of the hook, not a dark lead-in before it.

## Where not to split

- **Never run a line over the silent payoff.** The payoff shot has no lines and no talk spilling into it; the quiet before it is part of the joke. A hit sound may land on it, a voice may not.
- **Not on a hard joke cut.** A `smash_cut` gets its force from picture and sound changing together. Splitting it blunts the shock.
- **Not on the cut that matches a hit sound.** When a sound effect lands on an action, the cut falls on that sound, not before or after it.
- **Not everywhere.** If every cut is split, nothing feels like a cut any more. Use split edits where they carry something and plain cuts for the rest.

## How split edits fail

- A J-cut sound the next shot never explains, so the viewer is left confused.
- An L-cut that runs so long the viewer forgets who is speaking.
- Two voices overlapping at the seam, so neither line is understood.
- On-screen captions that follow the picture while the voice has already moved, so text and speech disagree.
