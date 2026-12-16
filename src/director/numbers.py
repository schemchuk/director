"""Platform numbers and the producer's findings, joined to plans (T11, spec F5, F6, ADR 006,
ADR 010).

Where to read comes from the producer's `config/projects.toml`: each project's `stats`
folder (`stats/v1` or `stats/v1.1`, one file per video, schemas copied from the producer)
and the data clone's `findings/` folder (`findings/v1`). A reel is joined to the director by
its `plan_id`, and the plan id names the style (`plan-<script>-<style>-<time>`, see
`direct.plan_id`). A reel counts for its style when it has a plan of a known style and a
retention curve. No numbers lesson for a style below `MIN_REELS` such reels: its reels and
findings are held back, and the summary says so. A finding is a candidate only when it joins
to a plan (its own `plan_id`, or its video's) of a style that has the sample.

Ids and numbers only come in: never a line's text, a title or a token.
"""

from __future__ import annotations

import json
import os
import re
import statistics
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from director import contracts

MIN_REELS = 10
HOOK_S = 3.0
STATS = {
    "stats/v1": "stats.v1.json",
    "stats/v1.1": "stats.v1.1.json",
    "stats/v1.2": "stats.v1.2.json",
    "stats/v1.3": "stats.v1.3.json",
}
DEFAULT_CONFIG = "~/VS_Code_projects/studio/team/producer/config/projects.toml"
_TIME = r"[0-9]{8}T[0-9]{6}Z"


class NumbersError(Exception):
    """The producer's config cannot be read."""


@dataclass(frozen=True)
class Reel:
    project: str
    video_id: str
    plan_id: str | None
    style: str | None
    duration_s: float
    views: int
    average_view_percentage: float | None
    curve: list[tuple[float, float]]  # (share of the length, audienceWatchRatio)
    timeline: list[dict[str, Any]]

    @property
    def source(self) -> str:
        return f"stats:{self.project}/{self.video_id}"

    def watching(self, share: float) -> float | None:
        """audienceWatchRatio at a share of the length, read off the curve in a straight line."""
        if not self.curve:
            return None
        before = self.curve[0]
        for point in self.curve:
            if point[0] >= share:
                if point[0] == before[0]:
                    return point[1]
                part = (share - before[0]) / (point[0] - before[0])
                return before[1] + part * (point[1] - before[1])
            before = point
        return self.curve[-1][1]

    def steepest_drop(self) -> tuple[float, float, float] | None:
        """(start s, end s, loss) between two neighbouring points where most viewers leave."""
        pairs = list(zip(self.curve, self.curve[1:], strict=False))
        if not pairs:
            return None
        a, b = max(pairs, key=lambda p: p[0][1] - p[1][1])
        return a[0] * self.duration_s, b[0] * self.duration_s, a[1] - b[1]

    def at(self, second: float) -> list[str]:
        """The beat and shot ids playing at a second of the video."""
        return [
            f"{s['kind']} {s['id']}"
            for s in self.timeline
            if s["kind"] in ("beat", "shot") and s["start_s"] <= second < s["end_s"]
        ]


@dataclass(frozen=True)
class Finding:
    id: str
    project: str
    video_id: str
    plan_id: str | None
    style: str | None
    doc: dict[str, Any]

    @property
    def source(self) -> str:
        return f"finding:{self.id}"


@dataclass
class Numbers:
    """All that was read, what could not be read, and the sample gate."""

    reels: list[Reel] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    minimum: int = MIN_REELS
    styles: list[str] = field(default_factory=list)  # the catalogue, for the progress lines

    def by_style(self) -> dict[str, list[Reel]]:
        found: dict[str, list[Reel]] = {}
        for reel in self.reels:
            if reel.style and reel.curve:
                found.setdefault(reel.style, []).append(reel)
        return found

    def ready(self) -> dict[str, list[Reel]]:
        """The styles with the sample, and their reels."""
        return {s: r for s, r in self.by_style().items() if len(r) >= self.minimum}

    def candidates(self) -> list[Finding]:
        return [f for f in self.findings if f.style in self.ready()]

    def sources(self) -> set[str]:
        """The sources a numbers lesson may name: the reels and findings given to the model."""
        ready = self.ready()
        return {r.source for reels in ready.values() for r in reels} | {
            f.source for f in self.candidates()
        }

    def progress(self) -> dict[str, int]:
        """Reels with a plan and a curve, for every style of the catalogue: a wait shows how
        far it is from the sample, not a bare zero."""
        found = self.by_style()
        return {s: len(found.get(s, [])) for s in sorted(set(self.styles) | set(found))}

    def gate(self) -> str:
        """In one paragraph: what was read and what the sample lets through."""
        planned = sum(r.plan_id is not None for r in self.reels)
        counts = ", ".join(f"{s} {len(r)}" for s, r in sorted(self.by_style().items())) or "none"
        unplanned = sum(f.style is None for f in self.findings)
        return (
            f"{len(self.reels)} reel(s) read, {planned} made from a plan; reels with a plan "
            f"and a curve by style: {counts} (a numbers lesson needs {self.minimum}). "
            f"{len(self.findings)} finding(s), {len(self.candidates())} usable, {unplanned} "
            f"without a plan."
            + (f" {len(self.problems)} file(s) refused." if self.problems else "")
        )


def progress_lines(progress: dict[str, int], minimum: int = MIN_REELS) -> list[str]:
    """One line a style: "lively-comedy: 4 of 10 reels with a plan and a curve"."""
    return [f"{s}: {n} of {minimum} reels with a plan and a curve" for s, n in progress.items()]


def config_path(given: Path | None = None) -> Path:
    return given or Path(os.environ.get("DIRECTOR_PRODUCER_CONFIG", DEFAULT_CONFIG)).expanduser()


def places(config: Path) -> tuple[list[tuple[str, Path]], Path | None]:
    """The projects' stats folders and the findings folder, from the producer's config."""
    try:
        doc = tomllib.loads(config.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as err:
        raise NumbersError(f"cannot read the producer's config {config}: {err}") from None
    stats = [
        (str(p["name"]), Path(str(p["stats"])).expanduser())
        for p in doc.get("project", [])
        if p.get("stats")
    ]
    data = doc.get("data", {}).get("path")
    return stats, Path(str(data)).expanduser() / "findings" if data else None


def style_of(plan_id: str | None, styles: list[str]) -> str | None:
    """The style a plan id names, if it is one of the catalogue."""
    if not plan_id:
        return None
    for style in sorted(styles, key=len, reverse=True):
        if re.fullmatch(rf"plan-.+-{re.escape(style)}-{_TIME}", plan_id):
            return style
    return None


def read_stats(path: Path) -> dict[str, Any]:
    """A stats file checked against the schema of its own minor; an unknown minor is refused."""
    doc = contracts.load(path)
    name = doc.get("contract") if isinstance(doc, dict) else None
    if name not in STATS:
        raise contracts.ContractError(
            str(path), [f"contract is {name!r}; this director reads {', '.join(STATS)}"]
        )
    schema = json.loads((contracts.schema_dir() / STATS[name]).read_text(encoding="utf-8"))
    errors = Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(doc)
    problems = [f"{'.'.join(map(str, e.absolute_path)) or '(top)'}: {e.message}" for e in errors]
    if problems:
        raise contracts.ContractError(str(path), problems)
    loaded: dict[str, Any] = doc
    return loaded


def _reel(doc: dict[str, Any], styles: list[str]) -> Reel:
    retention = doc["retention"]
    points = retention.get("points", []) if retention["status"] == "ok" else []
    curve = sorted((p["elapsedVideoTimeRatio"], p["audienceWatchRatio"]) for p in points)
    return Reel(
        doc["project"],
        doc["video_id"],
        doc["plan_id"],
        style_of(doc["plan_id"], styles),
        doc["duration_s"],
        doc["totals"]["views"],
        doc["totals"]["average_view_percentage"],
        curve,
        doc["timeline"],
    )


def read(config: Path, styles: list[str], minimum: int = MIN_REELS) -> Numbers:
    """Every stats file and finding the producer's config points at, joined to plans."""
    found = Numbers(minimum=minimum, styles=list(styles))
    stats, findings_dir = places(config)
    for _project, folder in stats:
        for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            try:
                found.reels.append(_reel(read_stats(path), styles))
            except contracts.ContractError as err:
                found.problems.append(str(err))
    plans = {(r.project, r.video_id): r.plan_id for r in found.reels}
    seen: set[str] = set()
    for path in (
        sorted(findings_dir.glob("*.json")) if findings_dir and findings_dir.is_dir() else []
    ):
        try:
            doc = contracts.load(path)
            contracts.validate(doc, "findings", str(path))
        except contracts.ContractError as err:
            found.problems.append(str(err))
            continue
        for item in doc["findings"]:
            if item["id"] in seen:
                continue
            seen.add(item["id"])
            src = item["source"]
            plan = src.get("plan_id") or plans.get((src["project"], src["video_id"]))
            found.findings.append(
                Finding(
                    item["id"], src["project"], src["video_id"], plan, style_of(plan, styles), item
                )
            )
    return found


def _share(value: float | None) -> str:
    return "?" if value is None else f"{value:.2f}"


def _median(values: list[float | None]) -> str:
    known = [v for v in values if v is not None]
    return _share(statistics.median(known)) if known else "?"


def summary(numbers: Numbers) -> str:
    """The numbers in short text for the learn prompt: per style with the sample, each reel
    and each usable finding by its source."""
    parts = ["\n".join([numbers.gate(), *progress_lines(numbers.progress(), numbers.minimum)])]
    for style, reels in sorted(numbers.ready().items()):
        avp = _median([r.average_view_percentage for r in reels])
        hook = _median([r.watching(HOOK_S / r.duration_s) for r in reels])
        end = _median([r.watching(1.0) for r in reels])
        lines = [
            f"## Style {style}: {len(reels)} reels",
            f"Median average view percentage {avp}, median watching at {HOOK_S:g} s {hook}, "
            f"median watching at the end {end}.",
        ]
        for r in reels:
            drop = r.steepest_drop()
            where = (
                f"steepest drop {drop[0]:.1f}-{drop[1]:.1f} s (-{drop[2]:.2f}) during "
                f"{', '.join(r.at((drop[0] + drop[1]) / 2)) or 'no beat or shot'}"
                if drop
                else "no drop"
            )
            lines.append(
                f"- {r.source} (plan {r.plan_id}, {r.duration_s:g} s, {r.views} views): "
                f"average view percentage {_share(r.average_view_percentage)}, watching at "
                f"{HOOK_S:g} s {_share(r.watching(HOOK_S / r.duration_s))}, {where}"
            )
        parts.append("\n".join(lines))
    usable = numbers.candidates()
    if usable:
        lines = ["## The producer's findings"]
        for f in usable:
            d = f.doc
            n, m = d["numbers"], d["moment"]
            target = ", ".join(f"{k} {v}" for k, v in sorted(d["target"].items()))
            lines.append(
                f"- {f.source} (style {f.style}, plan {f.plan_id}): {m['start_s']:g}-"
                f"{m['end_s']:g} s at {target}; {n['metric']} {n['value']:g} against "
                f"{n['baseline']:g} over {n['videos']} videos; confidence {d['confidence']}; "
                f"hypothesis: {d['hypothesis']}"
            )
        parts.append("\n".join(lines))
    return "\n\n".join(parts)
