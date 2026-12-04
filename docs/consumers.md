# Consumers: how a project calls the director

A project (a reel maker, a factory of clips) does not import the director. It runs the
director's CLI from the **live clone**, JSON in, JSON out (ADR 005). So a lesson merged on
`main` reaches every project on its next call, while the contract major it pins keeps the
format from changing under it.

## The live clone

`~/.local/share/director`, always on `main`. Set up once:

```sh
git clone git@github.com:schemchuk/director.git ~/.local/share/director
cd ~/.local/share/director && uv sync
```

`uv sync` needs read access to the private `schemchuk/brain` repo (the model runner).
Do not edit files there and do not switch branches: work in a dev checkout.

When `director direct` runs from that clone it first checks the clone is on `main`, then
pulls (`git pull --rebase`). Off `main` it refuses (exit 2) and says how to go back. When
the pull fails (offline) it warns on stderr and directs with the knowledge it has. A dev
checkout is never pulled. `DIRECTOR_HOME` moves the clone elsewhere (tests use it).

`director where` tells which checkout runs: `... (live clone, on main)` or
`... (dev checkout; the live clone is ...)`; exit 1 when the live clone is off `main`.

## Calling it

From any folder:

```sh
D="uv run --project $HOME/.local/share/director director"
$D validate script reel/script.json
$D direct reel/script.json --contract v1 --style lively-comedy --out reel/plan.json
$D check reel/plan.json --script reel/script.json --json
$D styles --json
```

Relative paths are read from the folder the project calls from.

| Command | Out | Exit |
|---------|-----|------|
| `validate script\|plan\|findings <file> [--script s]` | `ok` line | 0 ok, 1 invalid |
| `direct <script> [--style] [--contract v1] [--out plan] [--avoid field:values]` | JSON on stdout: plan, ok, failures, tries | 0 pass, 1 plan fails the rules, 2 bad input or live clone off `main`, 3 model error |
| `check <plan> --script <s> [--style] [--json] [--avoid field:values]` | verdict | 0 pass, 1 fail, 2 invalid |
| `styles [--json]` | the style catalogue | 0 |

`--avoid` (repeatable) names what your engine cannot render: `size`, `angle`, `move` or
`transition` values, e.g. `--avoid angle:overhead,pov --avoid move:crane,orbit`. The model
is told, and a plan still using one fails the rule `avoid` by shot id.

When your lines are voiced, give each line's `length_s` (seconds, `script/v1.1`) and the
voiced reel's length as `target.length_s`: the rule `line-fits` then keeps every line's
shots at least as long as the line.

## From a Claude Code session: the plugin

The plugin `director` (this repo's `plugin/`, marketplace `.claude-plugin/marketplace.json`)
gives every session on his machine the skill `direct-a-reel` and the MCP tools `direct`,
`check`, `styles`, `lessons`. Its server runs `director mcp` from the live clone, so it
uses the knowledge on `main`, like the CLI. Paths go to the tools as absolute paths.
Installed for his user once:

```sh
claude plugin marketplace add ~/.local/share/director
claude plugin install director@director
```

## Pinning the contract major

- Always pass `--contract v1` to `direct`, and keep the major your code reads in one place.
- A plan names its contract (`"contract": "shotplan/v1"`); read that field and refuse a
  major you do not know instead of guessing.
- A new major appears only when an old plan would no longer validate (ADR 002). The
  director keeps writing the old major for as long as any consumer asks for it; moving to
  the new one is a task in the consumer, done on its own schedule.
- Minor changes (new optional fields) come at once; ignore fields you do not use.

## CI of a consumer

CI has no subscription and no live clone: commit a recorded plan (the `--out` file of a
real run) and test the project against it. Running `direct` is for his machine only.
