---
name: direct-a-reel
description: Direct a short vertical reel with the studio's director - turn a script (script/v1) into a checked shot plan (shotplan/v1), list the styles, or check a plan. Use when a project asks for a shot plan, direction, a storyboard of shots for a reel, or "зрежисуй рілс".
---

# Direct a reel

The director plans shots; it renders nothing. Its tools come from the MCP server `director`
(from the live clone `~/.local/share/director`, always on `main`).

1. **Script.** You need a `script/v1` file (beats, lines with speakers, actions; `length_s`
   on lines when the voice is already recorded). The consumer project writes it (Hivewood:
   `hivewood beats <episode>`). The director does not write scripts.
2. **Style.** Call `styles` and pick one, or use the script's `style`. Tell him the choice.
3. **Engine limits.** Ask the project's assembly what it cannot shoot and pass it as
   `avoid`, e.g. `["angle:overhead,pov", "move:crane,orbit"]`. Pass the sound ids the
   project has as `sounds`, e.g. `["knock", "plate-scrape"]`, so each plan sound has a file. Pass the movement ids the project's heroes have (a drawn
   project: `walk`, `wave`, `head_shake`, ...) as `moves`; plan shots then carry `moves`
   (`shotplan/v1.1`) from that list only. When the project keeps a places file (YAML, a list
   of `id` and `about`), pass its absolute path as `places`: every shot then gets a `place`
   from it (`shotplan/v1.3`), picked by the script.
   A long episode (4-6 min, script `parts`: opening, moments, bridges, finale) goes to the
   style `lively-comedy-long`; for each moment kept from a released reel pass that reel's
   stored plan and script as `reuse` (`[{"plan": ..., "script": ...}]`).
4. **Direct.** Call `direct` with the absolute script path, `style`, `avoid`, `sounds`, `moves`, `places`, and `out` for
   the plan file. It takes minutes: up to three model answers, each checked.
5. **Verdict.** `ok: true`: hand the `out` file to the assembly. `ok: false`: show him the
   failures (rule, shot, why) and ask whether to run again or change the script.

To judge a plan made elsewhere, call `check` with plan and script paths. `lessons` lists what
the director learned. Same work without MCP, one Bash command from the project folder:

```sh
"${CLAUDE_PLUGIN_ROOT}/bin/director" direct <script.json> --style <id> --avoid angle:overhead,pov --sounds knock,plate-scrape --moves walk,head_shake --places <places.yaml> --out <plan.json>
```

Report to him in Ukrainian, short: style, ok or the failures, where the plan is.
