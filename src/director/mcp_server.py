"""MCP server of the plugin (T08, ADR 005): `direct`, `check`, `styles`, `lessons`.

A local stdio server, started by the plugin from the live clone (`plugin/bin/director mcp`),
so every session uses the knowledge on `main`. The tools call `director.api`, the same
calls as the CLI. Paths are files on this machine: absolute, or relative to the folder the
session runs in. Bad input reaches the agent as a tool error.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from brain.claude import ClaudeError
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations

from director import __version__, api, direct

INSTRUCTIONS = """\
The director of the studio: a script (`script/v1`) in, a checked shot plan (`shotplan/v1`)
out. It renders nothing; the consumer's assembly turns the plan into video.
`styles` lists the styles. `direct` turns a script file into a plan, checked by the rules of
the style, rewritten by the model up to three answers; it takes minutes. `check` judges a
plan you already have. `avoid` keeps values out of the plan, e.g. "angle:overhead,pov" or
"move:crane,orbit", when your engine cannot shoot them. `sounds` gives the project's sound ids:
every sound in the plan is then one of them. `moves` gives the project's movement ids
(walk, head_shake, ...): a shot's `moves` are then only from them. `places` is the path of
the project's places file (YAML list of `{id, about}`): every shot then gets a `place` from
it, picked by the script. A long script (4-6 min, `parts`: opening, moments, bridges,
finale) goes to the style `lively-comedy-long`; `reuse` gives the stored plans of the reels
its moments were kept from. Give file paths as absolute paths.
"""

READ = ToolAnnotations(read_only_hint=True, open_world_hint=False)
# `direct` asks the model and pulls the live clone; it may write the plan to `out`.
DIRECT = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=True)


def _path(text: str) -> Path:
    return Path(text).expanduser().resolve()


def _run[T](action: Callable[[], T]) -> T:
    try:
        return action()
    except api.InputError as err:
        raise ToolError("\n".join(err.lines())) from err
    except ClaudeError as err:
        raise ToolError(f"director: model error: {err}") from err


def build(asker: Callable[[], direct.Asker] = direct.claude) -> MCPServer:
    """The server with its four tools; `asker` makes the model runner (a fake in tests)."""
    server: MCPServer = MCPServer(name="director", version=__version__, instructions=INSTRUCTIONS)

    @server.tool(annotations=READ)
    def styles() -> list[dict[str, Any]]:
        """The styles of the catalogue: id, name, summary, pace, payoff, the shot sizes,
        moves and transitions it prefers, and the rules it adds or tunes."""
        return _run(api.styles)

    @server.tool(annotations=READ)
    def check(
        plan: str,
        script: str,
        style: str | None = None,
        avoid: list[str] | None = None,
        sounds: list[str] | None = None,
        moves: list[str] | None = None,
        places: str | None = None,
    ) -> dict[str, Any]:
        """Judge a shot plan file against its script file by the direction rules.

        style: judge by this style instead of the one the plan names.
        avoid: values the plan must not use, each "field:v1,v2" (field angle, size, move,
          transition).
        sounds: the project's sound ids; a plan sound not among them fails.
        moves: the project's movement ids; a shot movement not among them fails.
        places: the project's places file (YAML, `{id, about}` each); a shot without a
          place or with one not in it fails.
        Returns ok, style, the rule ids applied and the failures (rule, shot, why).
        """
        return _run(
            lambda: api.check_files(
                _path(plan),
                _path(script),
                style,
                avoid or [],
                sounds or [],
                moves or [],
                _path(places) if places else None,
            )
        )

    @server.tool(annotations=DIRECT)
    def direct(
        script: str,
        style: str | None = None,
        contract: str = "v1",
        avoid: list[str] | None = None,
        out: str | None = None,
        sounds: list[str] | None = None,
        moves: list[str] | None = None,
        places: str | None = None,
        reuse: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """Turn a script file (`script/v1`) into a checked shot plan. Takes minutes.

        style: default the script's style. contract: the shotplan major (v1).
        avoid: values to keep out, each "field:v1,v2", e.g. "angle:overhead,pov".
        out: also write the plan to this file.
        sounds: the project's sound ids, e.g. ["knock", "plate-scrape"]; every plan sound is
          one of them (assembly finds a file for each). Without it sound is free text.
        moves: the project's movement ids, e.g. ["walk", "head_shake"]; a shot's `moves`
          (who, move) are only from them. Without it the plan has no `moves`.
        places: the project's places file (YAML, `{id, about}` each); every shot gets a
          `place` from it, picked by the script. Without it the plan has no `place`.
        reuse: for a long script with parts, reels whose stored plans its moments keep, each
          {"plan": <reel plan file>, "script": <reel script file>}; the part whose `reel` is
          that script's id gets the plan's shots as they are.
        Returns ok, tries, the plan and its failures (empty when ok); `warning` if the live
        clone could not pull and ran on the knowledge it had.
        """
        target = _path(out) if out else None
        directed = _run(
            lambda: api.direct_file(
                _path(script),
                asker(),
                style,
                contract,
                avoid or [],
                target,
                sounds or [],
                moves or [],
                _path(places) if places else None,
                [(_path(r["plan"]), _path(r["script"])) for r in reuse or []],
            )
        )
        result = directed.direction.as_dict()
        if directed.warning:
            result["warning"] = directed.warning
        if target is not None:
            result["out"] = str(target)
        return result

    @server.tool(annotations=READ)
    def lessons() -> list[dict[str, Any]]:
        """Lessons the director learned and keeps (changes to its knowledge), newest first:
        id, title, source, commit, date, and the command that rolls each back."""
        return api.kept_lessons()

    return server


def main() -> None:
    """Serve on stdio until the session ends."""
    build().run("stdio")
