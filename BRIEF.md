# Director: brief

Written 2026-12-01 from Volodymyr's words in a Hivewood session, before the interview, so
every session knows his intent in advance. Everything below is intent, not decision: the
interview confirms or changes it.

## Why it exists

The first Hivewood reel he approved («Пенальті на педалях», 17.5 s) felt bland. The length
was fine. The trouble was that it was all dialogue in one fixed frame: the silent payoff
(the wife starts pedalling, the men secretly switch to football) was never shown, and no
line had its own shot. He plans to give the heroes more detail and later move to 3D, so
the direction has to be first-rate.

## What he said, point by point

1. The director is a separate project, built like the brain. Hivewood, the beekeeper factory
   and future projects connect to it.
2. Everything runs within the Claude subscription, without paid APIs or engines, for now.
   Strong, paid engines may come later, so the way there must stay open.
3. The style he wants is lively and dynamic.
4. Improvements made here should reach the connected projects at once.
5. Where the assembly (plan to video, per engine) lives is open. He asked for a proposal.
6. All the firm's projects will live under `~/VS_Code_projects/studio/`. Moving hivewood,
   beekeeper-ai-integrator, postpilot and the brain there is a separate step, after the
   002 release.

## Proposal discussed before the interview (not decided)

Four layers, each its own project: brain (who we are), director (how to shoot: a shot
plan), assembly (what to shoot with: plan to video, one adapter per engine), postpilot
(where to publish). The director renders nothing. Its output is a versioned, engine-agnostic
contract `shotplan`, written in stage and camera terms rather than pixels, so the same plan can
drive 2D Remotion today, Remotion + React Three Fiber in 3D, Blender, or a paid video model
later. The first Remotion adapter lives in Hivewood, and it moves into a shared assembly
project once a second project needs it. Delivery is a plugin with a skill and MCP tools
(`direct`, `check`, `styles`), like the brain. Knowledge is seeded from DirectorSKILL (MIT,
github.com/wuwangzhang1216/DirectorSKILL), credited, and rewritten for our needs.

## Process

Built by the brain's gates: `docs/00-interview.md` .. `docs/03-tasks.md`, then code.
