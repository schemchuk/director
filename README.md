# director

The director of a small AI video studio. It takes a script and returns a **shot plan**: which
shot shows which line or beat, how long, how big, how the camera moves, where the silent payoff
lands. The plan is a versioned, engine-agnostic contract (`shotplan/v1`), written in stage and
camera terms rather than pixels, so the same plan can drive 2D Remotion today, 3D later, or a
paid video model one day. The director renders nothing.

## Why

The first reel of a consumer project was all dialogue in one fixed frame: no line had its own
shot and the payoff was never shown. Direction has to be a craft of its own, checked by rules,
and it has to get better over time: from the web, from platform numbers and from the
producer's findings, each lesson tested and reversible.

## How it works

- **direct:** a model writes the plan from the script and a style (`brain.claude`, headless
  `claude -p`, within a subscription, no paid APIs).
- **check:** deterministic rules (minimum shots, every line has a shot, the payoff is shown,
  pace per style) pass or fail a plan with reasons; failures go back to the model.
- **learn:** lessons change only `knowledge/` and `examples/`, run the whole test suite, and
  are kept as one commit or dropped.
- **skills:** a free skill (MIT, Apache-2.0, BSD, CC0) is pinned to a commit, scanned and
  reviewed by a model for hidden instructions, then vendored into the plugin; anything paid
  or needing a key becomes a proposal in Telegram.

Design: [docs/01-spec.md](docs/01-spec.md), [docs/02-architecture.md](docs/02-architecture.md),
decisions in [docs/decisions/](docs/decisions/), tasks in [docs/03-tasks.md](docs/03-tasks.md).

## Status

Under construction: skeleton and CI (T01), contracts `script/v1` and `shotplan/v1` (T02),
check engine and the first rules (T03), styles catalogue (T04), craft knowledge (T05), direct: script to checked plan through
the model (T06, prompt in [prompts/](prompts/)), live clone (T07: projects call the CLI
from `~/.local/share/director`, see [docs/consumers.md](docs/consumers.md)), Claude Code plugin
(T08: skill `direct-a-reel`, MCP tools `direct`, `check`, `styles`, `lessons` in
[plugin/](plugin/)), lessons (T09: `director lessons apply|list|rollback`, format in
[src/director/lessons.py](src/director/lessons.py)), learning from the web and the numbers
with a daily round, told to him on Mondays and when a lesson is kept (T10-T13, T21), skills (T14: `director skills
find|add|list`, vendored into [plugin/skills/vendor/](plugin/skills/vendor/), recorded in
[skills.lock.yaml](skills.lock.yaml)). Schemas
and generic samples are in [schema/](schema/); rules in [knowledge/rules/](knowledge/rules/) and
styles in [knowledge/styles/](knowledge/styles/), each with pass and fail examples in
[examples/](examples/); direction craft for the model in [knowledge/craft/](knowledge/craft/). A plan is checked by the base rules plus those of its style; a base rule marked `opt_in` holds only in a style that names it (T24). See [docs/STATUS.md](docs/STATUS.md).

## Develop

```sh
uv sync
uv run pre-commit install
uv run pytest
uv run director --version
uv run director validate plan schema/samples/shotplan.v1.json --script schema/samples/script.v1.json
uv run director check schema/samples/shotplan.v1.json --script schema/samples/script.v1.json
uv run director styles
uv run director where
uv run director direct schema/samples/script.v1.json --style lively-comedy --out plan.json
```

`uv sync` needs read access to the private `schemchuk/brain` repo (the runner, ADR 003).
`director direct` calls `claude -p` on the subscription; tests use a fake runner.
`director lessons apply <lesson.yaml>` works only on a clean `main` (the live clone): it
writes the lesson's files, runs the knowledge check and `pytest`, then commits and pushes
or drops (exit 1, logged). `director lessons rollback <id>` reverts one. Tests must not pin
the current knowledge values: a kept lesson changes them and the suite runs again.
`director skills add <https-git-url> --path <folder of SKILL.md>` checks one skill and, when
clean, vendors it as one commit (removed by `git revert`); `director skills find "<need>"`
asks the model (web search only) for candidates and adds the first free one that passes.
`--avoid angle:overhead,pov --avoid move:crane,orbit` (on `direct` and `check`) keeps what
the caller's engine cannot render out of the plan.

## License

MIT, see [LICENSE](LICENSE). Third-party knowledge is credited in [NOTICE](NOTICE).
