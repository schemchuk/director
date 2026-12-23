"""The check (ADR 004): deterministic code that passes or fails a shot plan.

A check primitive is a function over a valid plan and its script that returns problems. A
rule (`knowledge/rules/*.yaml`) picks one primitive and its parameters. New primitives are
code and come in a reviewed task; learning only picks, tunes and combines them.
"""

import re
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from typing import Any

from director import parts

Doc = dict[str, Any]


@dataclass(frozen=True)
class Problem:
    """What a primitive finds: the shot it is about (None for the plan as a whole) and why."""

    shot: str | None
    why: str


@dataclass(frozen=True)
class Failure:
    """A problem under the rule that found it."""

    rule: str
    shot: str | None
    why: str

    def as_dict(self) -> dict[str, str | None]:
        return asdict(self)

    def __str__(self) -> str:
        where = f" [{self.shot}]" if self.shot else ""
        return f"{self.rule}{where}: {self.why}"


@dataclass(frozen=True)
class Rule:
    """A rule file of `knowledge/rules/`: its id (the file name), a primitive and its
    parameters, and the reason the rule exists."""

    id: str
    primitive: str
    params: dict[str, Any]
    reason: str
    opt_in: bool = False  # holds only in a style that names it under its `rules` (T24)

    def tuned(self, params: dict[str, Any]) -> "Rule":
        """The same rule with some parameters set otherwise (a style's tuning); a rule a
        style tunes holds in it, an opt-in one too."""
        return Rule(self.id, self.primitive, {**self.params, **params}, self.reason, self.opt_in)


Primitive = Callable[..., list[Problem]]
PRIMITIVES: dict[str, Primitive] = {}


def primitive(fn: Primitive) -> Primitive:
    PRIMITIVES[fn.__name__] = fn
    return fn


def _ids(items: Iterable[str]) -> str:
    return ", ".join(items)


def _events(script: Doc, kind: str) -> list[Doc]:
    return [e for b in script["beats"] for e in b["events"] if e["kind"] == kind]


@primitive
def min_shots(plan: Doc, script: Doc, *, count: int = 3) -> list[Problem]:
    """The reel is not one fixed frame: at least `count` shots."""
    shots = len(plan["shots"])
    if shots >= count:
        return []
    return [Problem(None, f"{shots} shot(s); at least {count} are needed, not one fixed frame")]


@primitive
def line_has_shot(plan: Doc, script: Doc, *, max_lines: int = 1) -> list[Problem]:
    """Every spoken line is in a shot that carries at most `max_lines` lines."""
    problems = []
    for line in _events(script, "line"):
        carrying = [s for s in plan["shots"] if line["id"] in s.get("line_ids", [])]
        if not carrying:
            problems.append(Problem(None, f"line {line['id']} is in no shot"))
        elif all(len(s["line_ids"]) > max_lines for s in carrying):
            shot = carrying[0]
            others = [i for i in shot["line_ids"] if i != line["id"]]
            problems.append(
                Problem(
                    shot["id"],
                    f"line {line['id']} shares the shot with {_ids(others)}; give it its own shot",
                )
            )
    return problems


@primitive
def payoff_has_shot(plan: Doc, script: Doc, *, silent: bool = True) -> list[Problem]:
    """Every silent payoff of the script is shown; with `silent`, in a shot with no lines."""
    problems = []
    for action in _events(script, "action"):
        if not action.get("payoff", False):
            continue
        showing = [s for s in plan["shots"] if action["id"] in s.get("action_ids", [])]
        if not showing:
            problems.append(Problem(None, f"silent payoff {action['id']} is shown in no shot"))
        elif silent and all(s.get("line_ids") for s in showing):
            shot = showing[0]
            problems.append(
                Problem(
                    shot["id"],
                    f"silent payoff {action['id']} shares the shot with lines "
                    f"{_ids(shot['line_ids'])}; show it in its own shot",
                )
            )
    return problems


# What a consumer's edit adds around speech (assembly's timing, its ADR 004): a breath
# between two lines in one shot and a tail after a shot's last line. Speech is never cut.
BREATH_S = 0.25
TAIL_S = 0.25
_EPSILON_S = 0.005  # rounding of plan seconds


def line_need(
    shot: Doc, lengths: dict[str, float], *, breath_s: float = BREATH_S, tail_s: float = TAIL_S
) -> float | None:
    """How long a shot must run to say its lines in full: the lines, a breath between two,
    a tail after the last. None when the shot has no line with a known length."""
    said = [lengths[i] for i in shot.get("line_ids", []) if i in lengths]
    if not said:
        return None
    return sum(said) + breath_s * (len(said) - 1) + tail_s


def _line_lengths(script: Doc) -> dict[str, float]:
    lines = (e for b in script.get("beats", []) for e in b["events"] if e["kind"] == "line")
    return {e["id"]: e["length_s"] for e in lines if "length_s" in e}


@primitive
def line_fits(
    plan: Doc,
    script: Doc,
    *,
    tolerance: float = 0.0,
    breath_s: float = BREATH_S,
    tail_s: float = TAIL_S,
) -> list[Problem]:
    """A shot carrying lines with `length_s` runs at least those lines, `breath_s` between
    two of them and `tail_s` after the last, less `tolerance` (a share of that need).
    Lines without a length are not judged."""
    lengths = _line_lengths(script)
    problems = []
    for shot in plan["shots"]:
        need = line_need(shot, lengths, breath_s=breath_s, tail_s=tail_s)
        if need is None:
            continue
        got = shot["length_s"]
        if got < need * (1 - tolerance) - _EPSILON_S:
            said = [i for i in shot["line_ids"] if i in lengths]
            problems.append(
                Problem(
                    shot["id"],
                    f"runs {got:g} s; lines {_ids(said)} take "
                    f"{sum(lengths[i] for i in said):g} s to say and need {need:.2f} s with "
                    f"{tail_s:g} s after the last"
                    + (f" and {breath_s:g} s between them" if len(said) > 1 else ""),
                )
            )
    return problems


@primitive
def total_length(
    plan: Doc, script: Doc, *, tolerance: float = 0.1, gap_s: float = 0.05
) -> list[Problem]:
    """The plan runs the script's length (within `tolerance`, a share of it) and its shots
    follow each other with no gap or overlap over `gap_s` up to the plan's end."""
    problems = []
    target = script["target"]["length_s"]
    length = plan["length_s"]
    if abs(length - target) > tolerance * target:
        problems.append(
            Problem(
                None,
                f"the plan runs {length:g} s; the script asks {target:g} s "
                f"(within {tolerance:.0%})",
            )
        )
    shots = plan["shots"]
    for before, shot in zip(shots, shots[1:], strict=False):
        end = before["start_s"] + before["length_s"]
        if abs(shot["start_s"] - end) > gap_s:
            word = "gap" if shot["start_s"] > end else "overlap"
            problems.append(
                Problem(
                    shot["id"],
                    f"starts at {shot['start_s']:g} s but the shot before ends at {end:g} s "
                    f"({word})",
                )
            )
    last = shots[-1]
    end = last["start_s"] + last["length_s"]
    if abs(end - length) > gap_s:
        problems.append(
            Problem(last["id"], f"the last shot ends at {end:g} s but the plan runs {length:g} s")
        )
    return problems


def _hooks(beats: list[Doc]) -> list[str]:
    hooks = [b["id"] for b in beats if b.get("role") == "hook"]
    return hooks or [beats[0]["id"]]


@primitive
def hook_first(plan: Doc, script: Doc, *, per_part: bool = False) -> list[Problem]:
    """The first shot starts at 0 s and shows the hook beat (role `hook`; with none, the
    first beat). With `per_part`, each part of a long script (T27) opens on its own hook."""
    hooks = _hooks(script["beats"])
    first = plan["shots"][0]
    problems = []
    if first["start_s"] != 0:
        problems.append(Problem(first["id"], f"the first shot starts at {first['start_s']:g} s"))
    if first["beat_id"] not in hooks:
        problems.append(
            Problem(
                first["id"],
                f"the first shot shows beat {first['beat_id']}, not the hook {_ids(hooks)}",
            )
        )
    for part, shots in parts.spans(plan, script)[1:] if per_part else []:
        hooks = _hooks(parts.sub_script(script, part)["beats"])
        if shots and shots[0]["beat_id"] not in hooks:
            why = f"part {part['id']} opens on beat {shots[0]['beat_id']}, not its hook"
            problems.append(Problem(shots[0]["id"], f"{why} {_ids(hooks)}"))
    return problems


@primitive
def shot_length_range(
    plan: Doc, script: Doc, *, min_s: float = 0.5, max_s: float = 4.0
) -> list[Problem]:
    """Every shot runs between `min_s` and `max_s`: the style's pace, shot by shot. A shot
    carrying lines may run past `max_s` as long as its lines need (see `line_need`)."""
    lengths = _line_lengths(script)
    problems = []
    for shot in plan["shots"]:
        length = shot["length_s"]
        need = line_need(shot, lengths) or 0.0
        if length < min_s:
            problems.append(
                Problem(
                    shot["id"], f"runs {length:g} s; the style holds a shot {min_s:g} s or more"
                )
            )
        elif length > max(max_s, need + TAIL_S) + _EPSILON_S:
            problems.append(
                Problem(shot["id"], f"runs {length:g} s; the style cuts by {max_s:g} s")
            )
    return problems


@primitive
def cut_rhythm(
    plan: Doc, script: Doc, *, mean_max_s: float = 3.0, same_size_run: int = 2
) -> list[Problem]:
    """The cuts keep a beat: the mean shot runs at most `mean_max_s`, and at most
    `same_size_run` shots in a row share one size (0 turns that part off). Speech sets its
    own pace: the time a line shot needs beyond `mean_max_s` (see `line_need`) is left out
    of the mean."""
    problems = []
    shots = plan["shots"]
    lengths = _line_lengths(script)

    def paced(shot: Doc) -> float:
        need = line_need(shot, lengths) or 0.0
        return float(shot["length_s"]) - max(0.0, need - mean_max_s)

    mean = sum(paced(s) for s in shots) / len(shots)
    if mean > mean_max_s:
        problems.append(
            Problem(
                None,
                f"the mean shot runs {mean:.3g} s; the style keeps it {mean_max_s:g} s or less",
            )
        )
    if same_size_run:
        run_start = 0
        for i in range(1, len(shots) + 1):
            if i < len(shots) and shots[i]["size"] == shots[run_start]["size"]:
                continue
            if i - run_start > same_size_run:
                ids = [s["id"] for s in shots[run_start:i]]
                problems.append(
                    Problem(
                        shots[run_start + same_size_run]["id"],
                        f"{i - run_start} {shots[run_start]['size']} shots in a row "
                        f"({_ids(ids)}); change the size by shot {same_size_run + 1}",
                    )
                )
            run_start = i
    return problems


def _framing(shot: Doc) -> list[tuple[str, str]]:
    return sorted((f["who"], f["where"]) for f in shot["frame"])


def _who(shot: Doc) -> str:
    return _ids(f"{who} {where}" for who, where in _framing(shot)) or "nobody"


@primitive
def loop_match(plan: Doc, script: Doc) -> list[Problem]:
    """A reel that loops ends where it begins: in a plan whose last shot passes by a
    `match_cut` (into the first one, on the replay), the last shot's `size` and `frame` (who
    is in it and where) equal the first shot's. A plan that does not loop is not judged."""
    shots = plan["shots"]
    first, last = shots[0], shots[-1]
    if len(shots) < 2 or last.get("transition") != "match_cut":
        return []
    problems = []
    if last["size"] != first["size"]:
        problems.append(
            Problem(
                last["id"],
                f"the reel loops, but the last shot is {last['size']} and the first "
                f"{first['size']}; end on the size it begins with",
            )
        )
    if _framing(last) != _framing(first):
        problems.append(
            Problem(
                last["id"],
                f"the reel loops, but the last shot frames {_who(last)} and the first "
                f"{_who(first)}; frame them as the first shot does",
            )
        )
    return problems


@primitive
def payoff_near_end(
    plan: Doc, script: Doc, *, last: int = 2, per_part: bool = False
) -> list[Problem]:
    """The biggest laugh ends the reel: the last shot that shows a silent payoff of the
    script is among the plan's last `last` shots, so only its reaction follows. A payoff
    shown in no shot is left to `payoff_has_shot`. With `per_part`, the same holds in each
    part of a long script (T27) for its own payoffs."""
    if per_part and parts.of(script):
        return [
            problem
            for part, shots in parts.spans(plan, script)
            if shots
            for problem in _payoff_near_end(shots, parts.sub_script(script, part), last)
        ]
    return _payoff_near_end(plan["shots"], script, last)


def _payoff_near_end(shots: list[Doc], script: Doc, last: int) -> list[Problem]:
    payoffs = {a["id"] for a in _events(script, "action") if a.get("payoff", False)}
    showing = [n for n, s in enumerate(shots) if payoffs & set(s.get("action_ids", []))]
    if not showing:
        return []
    at = showing[-1]
    after = len(shots) - 1 - at
    if after < last:
        return []
    return [
        Problem(
            shots[at]["id"],
            f"the payoff is followed by {after} shots ({_ids(s['id'] for s in shots[at + 1 :])}); "
            f"after it only {last - 1} reaction shot(s) and the end",
        )
    ]


@primitive
def held_frame(plan: Doc, script: Doc, *, max_s: float = 90.0) -> list[Problem]:
    """No stretch of shots in one part (in the whole plan, for a script without parts)
    keeps one size and one angle longer than `max_s`: a long story still changes the
    frame."""
    groups = [shots for _, shots in parts.spans(plan, script)] or [plan["shots"]]
    problems = []
    for shots in groups:
        run: list[Doc] = []
        for shot in [*shots, None]:
            if run and shot and (shot["size"], shot["angle"]) == (run[0]["size"], run[0]["angle"]):
                run.append(shot)
                continue
            held = sum(s["length_s"] for s in run)
            if held > max_s + _EPSILON_S:
                problems.append(
                    Problem(
                        run[0]["id"],
                        f"{held:g} s in {run[0]['size']} at {run[0]['angle']} angle "
                        f"({_ids(s['id'] for s in run)}); change the size or angle by {max_s:g} s",
                    )
                )
            run = [shot] if shot else []
    return problems


@primitive
def breaks_between_parts(
    plan: Doc, script: Doc, *, min_s: float = 90.0, max_s: float = 180.0
) -> list[Problem]:
    """A long plan (a script with parts, T27) marks a natural break every `min_s` to
    `max_s` seconds, each where a part starts, never in a line or a joke: from the start to
    the first break and between two breaks runs `min_s` to `max_s`, after the last break to
    the end at most `max_s`. A script without parts is not judged."""
    spans = parts.spans(plan, script)
    if not spans:
        return []
    starts = {part["id"]: shots[0]["start_s"] for part, shots in spans if shots}
    first = spans[0][0]["id"]
    problems, marks = [], [0.0]
    for brk in plan.get("breaks", []):
        part, at = brk["part_id"], brk["at_s"]
        if part == first or part not in starts:
            problems.append(Problem(None, f"a break before part {part}, which opens no stretch"))
        elif abs(at - starts[part]) > _EPSILON_S:
            problems.append(
                Problem(
                    None,
                    f"the break at {at:g} s is not where part {part} starts "
                    f"({starts[part]:g} s); a break never falls in a line or a joke",
                )
            )
        else:
            marks.append(float(at))
    marks = sorted(marks) + [float(plan["length_s"])]
    for n, (begin, end) in enumerate(zip(marks, marks[1:], strict=False)):
        run = end - begin
        if run > max_s + _EPSILON_S:
            problems.append(
                Problem(
                    None,
                    f"{begin:g}-{end:g} s runs {run:g} s without a break; "
                    f"mark one where a part starts by {max_s:g} s",
                )
            )
        elif n < len(marks) - 2 and run < min_s - _EPSILON_S:
            problems.append(
                Problem(None, f"{begin:g}-{end:g} s runs {run:g} s; breaks come {min_s:g} s apart")
            )
    return problems


def _products(script: Doc) -> dict[str, list[str]]:
    """The script's products (cast entries with `product`, script/v1.2): id -> names."""
    return {c["id"]: c["product"]["names"] for c in script["cast"] if "product" in c}


def _shows(shot: Doc, ids: Iterable[str]) -> bool:
    return any(f["who"] in ids and f["where"] != "off_screen" for f in shot["frame"])


@primitive
def product_early(plan: Doc, script: Doc, *, within_s: float = 3.0) -> list[Problem]:
    """A reel that shows a product shows it early: a shot with the product in its `frame`
    starts within the first `within_s` seconds. A script with no product is not judged."""
    products = _products(script)
    if not products:
        return []
    starts = [s["start_s"] for s in plan["shots"] if _shows(s, products)]
    if starts and min(starts) <= within_s + _EPSILON_S:
        return []
    first = f"first at {min(starts):g} s" if starts else "in no shot"
    return [
        Problem(
            None,
            f"the product {_ids(products)} is shown {first}; show it by {within_s:g} s",
        )
    ]


@primitive
def closing_hold(
    plan: Doc, script: Doc, *, min_s: float = 2.0, slow_push: bool = True
) -> list[Problem]:
    """A reel that shows a product closes on a hold: the last shot runs at least `min_s`
    and is `static` (or, with `slow_push`, a `push_in`). A script with no product is not
    judged."""
    if not _products(script):
        return []
    last = plan["shots"][-1]
    problems = []
    if last["length_s"] < min_s - _EPSILON_S:
        problems.append(
            Problem(last["id"], f"the last shot runs {last['length_s']:g} s; hold it {min_s:g} s")
        )
    moves = ("static", "push_in") if slow_push else ("static",)
    if last["move"] not in moves:
        problems.append(
            Problem(
                last["id"],
                f"the last shot moves by {last['move']}; close {' or '.join(moves)}",
            )
        )
    return problems


def _says(text: str, names: Iterable[str]) -> bool:
    return any(
        re.search(rf"(?<!\w){re.escape(n.strip())}(?!\w)", text, re.IGNORECASE) for n in names
    )


@primitive
def name_with_picture(plan: Doc, script: Doc) -> list[Problem]:
    """A shot whose line names the product (one of its `names`) shows it in its `frame`.
    A script with no product is not judged."""
    products = _products(script)
    lines = {e["id"]: e["text"] for e in _events(script, "line")}
    problems = []
    for shot in plan["shots"]:
        for line_id in shot.get("line_ids", []):
            named = [p for p, names in products.items() if _says(lines.get(line_id, ""), names)]
            missing = [p for p in named if not _shows(shot, [p])]
            if missing:
                problems.append(
                    Problem(
                        shot["id"],
                        f"line {line_id} names {_ids(missing)}, but the shot does not show it",
                    )
                )
    return problems


AVOIDABLE = ("size", "angle", "move", "transition")


@primitive
def avoid(plan: Doc, script: Doc, *, values: dict[str, list[str]] | None = None) -> list[Problem]:
    """No shot asks for what the caller's engine cannot render: `values` maps a shot field
    (`size`, `angle`, `move`, `transition`) to the values to keep out of the plan."""
    problems = []
    for shot in plan["shots"]:
        for field, banned in (values or {}).items():
            if shot.get(field) in banned:
                problems.append(
                    Problem(shot["id"], f"{field} {shot[field]} is not rendered by the engine")
                )
    return problems


def avoid_rule(text: Iterable[str]) -> Rule | None:
    """The rule of `--avoid field:value,value ...` (several allowed); None when empty.
    Raises ValueError on an unknown field."""
    values: dict[str, list[str]] = {}
    for item in text:
        field, sep, listed = item.partition(":")
        field = field.strip()
        if not sep or field not in AVOIDABLE:
            raise ValueError(
                f"--avoid {item!r}: give <field>:<value>,..., field one of {', '.join(AVOIDABLE)}"
            )
        values.setdefault(field, []).extend(v.strip() for v in listed.split(",") if v.strip())
    if not values:
        return None
    named = "; ".join(f"{f} {', '.join(v)}" for f, v in values.items())
    reason = f"The engine that renders this plan cannot do: {named}. Never use them."
    return Rule("avoid", "avoid", {"values": values}, reason)


def sound_id(text: str) -> str:
    """The sound id a plan's `sound` text asks for, by assembly's rule: lower case, each run
    of other characters a `-` ("Plate scrape" -> `plate-scrape`)."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


@primitive
def sounds_from(plan: Doc, script: Doc, *, ids: list[str] | None = None) -> list[Problem]:
    """Every shot's `sound`, if any, names one of the project's sounds (`ids`)."""
    known = set(ids or [])
    problems = []
    for shot in plan["shots"]:
        text = shot.get("sound")
        if text and sound_id(text) not in known:
            problems.append(
                Problem(shot["id"], f"sound {text!r} is not one of the project's sounds")
            )
    return problems


@primitive
def sounds_english(plan: Doc, script: Doc) -> list[Problem]:
    """Every shot's `sound`, if any, is a few words in English: the engine makes the sound from
    them and finds it by its id, and a text with no Latin letters gives no id (T29)."""
    problems = []
    for shot in plan["shots"]:
        text = shot.get("sound")
        if text and (not text.isascii() or not sound_id(text)):
            problems.append(Problem(shot["id"], f"sound {text!r} is not in English"))
    return problems


def english_sounds_rule() -> Rule:
    """The rule of every call without `--sounds` (T29): `sound` is free text in English."""
    reason = (
        'A shot\'s `sound` is a few plain words in English ("fire crackling", "door creak"), '
        "whatever the language of the lines and actions, or empty: the engine makes the sound "
        "from these words."
    )
    return Rule("sounds_english", "sounds_english", {}, reason)


def sounds_rule(text: Iterable[str]) -> Rule | None:
    """The rule of `--sounds id,id ...` (several allowed); None when empty."""
    ids: list[str] = []
    for item in text:
        for name in item.split(","):
            sid = sound_id(name)
            if sid and sid not in ids:
                ids.append(sid)
    if not ids:
        return None
    reason = (
        f"The project has only these sounds: {', '.join(ids)}. A shot's `sound` is one of "
        "these ids, written as is, or empty; never another sound."
    )
    return Rule("sounds", "sounds_from", {"ids": ids}, reason)


@primitive
def moves_from(plan: Doc, script: Doc, *, ids: list[str] | None = None) -> list[Problem]:
    """Every `moves` entry names a movement of the project; `from` and `to` come together."""
    known = set(ids or [])
    problems = []
    for shot in plan["shots"]:
        for entry in shot.get("moves", []):
            if entry["move"] not in known:
                problems.append(
                    Problem(
                        shot["id"],
                        f"movement {entry['move']!r} is not one of the project's movements",
                    )
                )
            if ("from" in entry) != ("to" in entry):
                problems.append(
                    Problem(
                        shot["id"], f"movement {entry['move']!r}: `from` and `to` come together"
                    )
                )
            elif "from" in entry and entry["from"] == entry["to"]:
                problems.append(
                    Problem(
                        shot["id"],
                        f"movement {entry['move']!r} starts and ends at {entry['from']!r}: "
                        "a walk that goes somewhere changes place",
                    )
                )
    return problems


def moves_rule(text: Iterable[str]) -> Rule | None:
    """The rule of `--moves id,id ...` (several allowed); None when empty."""
    ids: list[str] = []
    for item in text:
        for name in item.split(","):
            mid = name.strip()
            if mid and mid not in ids:
                ids.append(mid)
    if not ids:
        return None
    reason = (
        f"The project has only these movements: {', '.join(ids)}. A shot's `moves` entry "
        "(who, move) uses one of these ids, written as is; never another movement. A walk that "
        "goes somewhere also carries `from` and `to`, two different place words."
    )
    return Rule("moves", "moves_from", {"ids": ids}, reason)


@primitive
def places_from(plan: Doc, script: Doc, *, ids: list[str] | None = None) -> list[Problem]:
    """Every shot has a `place`, one of the project's places (`ids`)."""
    known = set(ids or [])
    problems = []
    for shot in plan["shots"]:
        place = shot.get("place")
        if place is None:
            problems.append(Problem(shot["id"], "the shot has no `place`"))
        elif place not in known:
            why = f"place {place!r} is not one of the project's places"
            problems.append(Problem(shot["id"], why))
    return problems


PLACE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


def places_rule(entries: Any) -> Rule | None:
    """The rule of `--places <file>`: the file's list of `{id, about}`; None when empty.
    A bad list raises ValueError."""
    if entries is None:
        return None
    if not isinstance(entries, list):
        raise ValueError("places: a list of {id, about} is expected")
    ids: list[str] = []
    lines: list[str] = []
    for n, entry in enumerate(entries, 1):
        if not isinstance(entry, dict) or set(entry) != {"id", "about"}:
            raise ValueError(f"places: entry {n} must have exactly `id` and `about`")
        pid, about = entry["id"], entry["about"]
        if not isinstance(pid, str) or not PLACE_ID.match(pid):
            raise ValueError(f"places: entry {n}: {pid!r} is not an id")
        if not isinstance(about, str) or not about.strip():
            raise ValueError(f"places: {pid}: `about` is empty")
        if pid in ids:
            raise ValueError(f"places: {pid} is listed twice")
        ids.append(pid)
        lines.append(f"  - `{pid}`: {' '.join(about.split())}")
    if not ids:
        return None
    reason = (
        "The project has only these places; every shot has a `place`, one of these ids, "
        "written as is, picked by what the script says (season, time, where it happens):\n"
        + "\n".join(lines)
    )
    return Rule("places", "places_from", {"ids": ids}, reason)


def run(plan: Doc, script: Doc, rules: Iterable[Rule]) -> list[Failure]:
    """Check a valid plan against its valid script. No failures means pass."""
    failures = []
    for rule in rules:
        for problem in PRIMITIVES[rule.primitive](plan, script, **rule.params):
            failures.append(Failure(rule.id, problem.shot, problem.why))
    return failures
