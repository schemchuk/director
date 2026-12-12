"""Direct (spec F1, F2): a script into a checked shot plan, through the model.

The job `direct` (`prompts/direct.md`, answer schema `prompts/direct.schema.json`) runs
through the brain's runner `brain.claude` (ADR 003). Its input is the style's choices, the
rules of the check with their reasons, all craft notes, and the script. The model answers
with shots; the director adds the plan's contract, id, script id, style, length and format,
validates the plan against the contract and checks it (ADR 004). A failed plan goes back
to the model with its failures; after `MAX_TRIES` answers the last plan comes back with
its failures and is not ok.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol

from brain.claude import Claude, Job

from director import check, contracts, knowledge
from director.check import Doc, Failure, Rule
from director.resources import data_dir

MAX_TRIES = 3  # the first answer and two rewrites; then the consumer gets the failures
JOB = Job("direct")


class Asker(Protocol):
    """What runs a job: `brain.claude.Claude` in life, a fake in tests."""

    def ask(self, job: Job, task: str) -> dict[str, Any]: ...


def claude() -> Claude:
    """The brain's runner on the director's prompts. The job gets no tools."""
    prompts = data_dir("prompts")
    return Claude(prompts=prompts, cwd=prompts.parent)


@dataclass
class Direction:
    """What `direct` returns: the last plan, its failures (none when ok), how many answers."""

    plan: Doc
    failures: list[Failure]
    tries: int
    history: list[list[Failure]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.failures

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "tries": self.tries,
            "plan": self.plan,
            "failures": [f.as_dict() for f in self.failures],
        }


def plan_id(script: Doc, style: str, now: datetime) -> str:
    return f"plan-{script['id']}-{style}-{now.strftime('%Y%m%dT%H%M%SZ')}"


def minor(shots: list[Doc]) -> str:
    """The lowest v1 minor that holds these shots; old readers skip what came later."""
    if any("place" in shot for shot in shots):
        return "v1.3"  # a shot's `place` came with the third minor
    moves = [m for shot in shots for m in shot.get("moves", [])]
    if any("from" in m for m in moves):
        return "v1.2"  # a walk's `from` and `to` came with the second
    if any("moves" in shot for shot in shots):
        return "v1.1"  # `moves` came with the first
    return "v1"


def build_plan(
    answer: dict[str, Any], script: Doc, style: str, contract: str, now: datetime
) -> Doc:
    """The model's shots inside a whole plan. The length is where the last shot ends."""
    shots = answer["shots"]
    last = shots[-1]
    if contract == "shotplan/v1":
        contract = f"shotplan/{minor(shots)}"
    return {
        "contract": contract,
        "id": plan_id(script, style, now),
        "script_id": script["id"],
        "style": style,
        "made_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "length_s": round(last["start_s"] + last["length_s"], 3),
        "format": dict(script["target"]["format"]),
        "shots": shots,
    }


def judge(plan: Doc, script: Doc, rules: list[Rule]) -> list[Failure]:
    """The contract first (a plan off it cannot be checked), then the rules."""
    try:
        contracts.validate(plan, "plan", "plan", script)
    except contracts.ContractError as err:
        return [Failure("contract", None, problem) for problem in err.problems]
    return check.run(plan, script, rules)


def _params(rule: Rule) -> str:
    if not rule.params:
        return ""
    return " (" + ", ".join(f"{k}={v}" for k, v in rule.params.items()) + ")"


def task(
    script: Doc,
    style: knowledge.Style,
    rules: list[Rule],
    notes: list[knowledge.CraftNote],
    last: tuple[Doc, list[Failure]] | None = None,
) -> str:
    """The input of the job: style, rules, craft, the script and, on a rewrite, the last
    plan with its failures."""
    target = script["target"]
    parts = [
        f"# Style: {style.name} (`{style.id}`)",
        style.summary,
        f"Pace: {style.pace}",
        f"Payoff: {style.payoff}",
        f"Sizes: {', '.join(style.sizes)}. Moves: {', '.join(style.moves)}. "
        f"Transitions: {', '.join(style.transitions)}.",
        "# Rules the plan must pass",
        "\n".join(f"- `{r.id}`: {r.reason}{_params(r)}" for r in rules),
        "# Craft notes",
        "\n\n".join(n.text.strip() for n in notes),
        "# The plan to write",
        f"Script `{script['id']}`, {target['length_s']:g} s, aspect {target['format']['aspect']}.",
        "# Script",
        "```json\n" + json.dumps(script, ensure_ascii=False, indent=2) + "\n```",
    ]
    if last is not None:
        plan, failures = last
        parts += [
            "# Your last plan",
            "```json\n" + json.dumps({"shots": plan["shots"]}, ensure_ascii=False) + "\n```",
            "# Why it failed",
            "\n".join(f"- {f}" for f in failures),
        ]
    return "\n\n".join(parts) + "\n"


def direct(
    script: Doc,
    style_id: str,
    asker: Asker,
    *,
    contract: str = "shotplan/v1",
    tries: int = MAX_TRIES,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    extra: tuple[Rule, ...] = (),
) -> Direction:
    """Direct a valid script in a style: ask, judge, ask again with the failures.
    `extra`: rules of this call only, such as the caller's `avoid`."""
    style = knowledge.style(style_id)
    rules = style.ruleset(knowledge.rules()) + list(extra)
    notes = knowledge.craft()
    last: tuple[Doc, list[Failure]] | None = None
    history: list[list[Failure]] = []
    for attempt in range(1, tries + 1):
        answer = asker.ask(JOB, task(script, style, rules, notes, last))
        plan = build_plan(answer, script, style.id, contract, now())
        failures = judge(plan, script, rules)
        history.append(failures)
        if not failures:
            return Direction(plan, [], attempt, history)
        last = (plan, failures)
    assert last is not None
    return Direction(last[0], last[1], tries, history)
