# 00 — Interview

Questions and Volodymyr's answers that define goals, constraints and scope.
Each round: max 5-6 questions, closed by a summary he confirms.

## Round 0 — intent before the interview (2026-12-01)

See BRIEF.md. In short: a shared director for all the firm's projects, built like the brain,
within the Claude subscription, with a lively and dynamic style, and improvements that reach
every consumer at once. The proposal of four layers (brain, director, assembly, postpilot) is
not decided yet.

## Round 1 (2026-12-01)

Questions asked:

1. **What it directs.** Only short vertical cartoons (Shorts, Reels, TikTok, 10-30 s), or also
   longer and horizontal videos, ads, live-action-style AI video? What should it never do?
2. **Who has the last word.** The director writes a shot plan and the project renders it
   without asking. Or you see the plan first (a storyboard of stills, a short description)
   and approve it. Or only on some projects?
3. **Style.** One house style ("lively, dynamic") with per-project tweaks, or a catalogue of
   styles each project or episode picks from? Are there cartoons or channels whose direction
   you want as a reference (we learn their methods, not copy their shots)?
4. **How we know it got better.** Your eye on a side-by-side, the platforms' retention and
   replay numbers, a score from a check, or a mix? What counts as "the director works" after
   the first month?
5. **Paid engines later.** What would make you turn on a paid engine (Veo, Kling, Runway...):
   an income threshold, a project that needs it, a quality wall? A monthly cap in EUR?
6. **The project itself.** Name `director`: keep it or give your own? Public repository like
   Hivewood (only craft, nothing personal) or private like the brain?

Answers (2026-12-01, picked from options with recommendations, plus his notes):

1. **What it directs:** short vertical cartoons (Shorts, Reels, TikTok, 10-60 s). The
   `shotplan` contract stays format-agnostic, so horizontal and longer video can come later.
2. **Last word:** no approval step. The director writes the plan and the project renders it.
3. **Style:** a catalogue of styles that a project or an episode picks from.
4. **Measure:** platform numbers (retention, watch to the end, replays).
5. **Paid engines:** the next two months run on free engines only. A later project of his
   will have its engine put requirements on accounting (cost tracking per render), and it
   may be connected through a server rather than an API. Not now, but a requirement for
   scaling: the design must leave room for it.
6. **Repo:** name `director`; it is already public on GitHub (`schemchuk/director`).

Open points for round 2: answers 2 and 4 together leave no human check and a signal that
needs many reels before it means anything; answer 3 needs the first styles named; answer 5
needs "accounting" made concrete enough to keep the door open.

## Round 2 (2026-12-01)

Questions asked, each with a recommendation:

1. **Guard without approval.** With no plan approval and platform numbers as the measure,
   nothing catches a bad plan in the first months (a few reels are noise). Should an
   automatic `check` block a plan that breaks the rules from rendering?
2. **First styles in the catalogue**, and references.
3. **Where assembly lives** (plan to video, per engine).
4. **"Improvements reach projects at once"** versus a change that breaks a project's render.

Answers (2026-12-01):

1. **Yes:** `check` blocks a plan that breaks the rules (everything in one frame, the payoff
   not shown, a line without its own shot); a failed plan is rewritten automatically, no
   human in the loop. Platform numbers are the long-term judge.
2. **Two styles to start:** lively comedy (Hivewood's gossip reels) and action / ad (the
   beekeeper factory, where he shows off his skill as an automation builder).
3. **A separate `assembly` project from the start**, not inside Hivewood. Cost tracking of
   paid engines will live there later.
4. **Knowledge and styles reach every project at once (like the brain); a breaking change
   of the `shotplan` format ships as a new version that each project adopts in its own task.**

## Summary (confirmed 2026-12-01: "переходь")

1. `director` is a shared, public project (`schemchuk/director`) that turns a script into a
   shot plan; it renders nothing.
2. Scope now: short vertical cartoons, 10-60 s (Shorts, Reels, TikTok). The plan is
   format-agnostic, so horizontal and longer video can come later without a rewrite.
3. Output: a versioned, engine-agnostic contract `shotplan` in stage and camera terms.
4. No human approval: an automatic `check` blocks a plan that breaks the direction rules,
   and the plan is rewritten until it passes.
5. Styles are a catalogue a project or an episode picks from; first two: lively comedy and
   action / ad.
6. Knowledge and styles reach connected projects at once; breaking `shotplan` changes come
   as a new version each project adopts on its own.
7. Rendering lives in a separate `assembly` project (one adapter per engine), from the start.
8. Next two months: free engines only, all within the Claude subscription. Later, paid
   engines (maybe reached through a server, not an API) with cost tracking per render in
   `assembly`; the contract must leave room for that.
9. Success: platform numbers (retention, watch to the end, replays) as the long-term judge.
10. Consumers: Hivewood first (reel 002 is the test case), then the beekeeper factory. The
    director holds no heroes, worlds or casts of any consumer.

## Round 3 (2026-12-01, after the spec draft)

He added: the director should reach the internet and learn by itself; it should be able to
install the skills it needs; for extra needs it contacts him and shows what, why, how much
it costs and how it makes our life better and income higher.

Questions asked, each with a recommendation, and his answers:

1. **Learning sources:** both our reels' platform numbers (what held the viewer, where he
   left) and the internet (direction craft, short-video trends, breakdowns of strong reels).
   What it learns becomes a new rule or style, with an example and a test.
2. **Guard on learning:** no human approval; a new rule or style takes effect by itself only
   if it passes its tests and all old examples; every change rolls back with one command; he
   gets a short "what I learned" report.
3. **Skills:** free, openly licensed skills it installs by itself after a safety check of
   their content, and reports; anything that costs money or needs an account or a key only
   through a proposal to him (what, why, cost, how it raises quality and income).
4. **Channel to him:** Telegram, a short message with "так / ні" buttons; he can answer by
   voice from the phone.

Summary additions (confirmed with the answers above):

11. The director learns by itself from platform numbers and the internet; a lesson takes
    effect only through passing tests, can be rolled back with one command, and is
    reported to him.
12. It installs free, openly licensed skills itself after a safety check; anything with a
    cost, an account or a key goes to him as a proposal with cost and benefit.
13. Reports and proposals reach him in Telegram with "так / ні" buttons.
