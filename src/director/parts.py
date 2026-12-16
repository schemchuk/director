"""A long script told in parts (T27, `script/v1.3`): opening, moments, bridges, finale.

A part holds some of the script's beats, in order; the parts cover every beat once. A shot
belongs to the part of its beat. A moment kept from a reel (`reel`, the reel script's id) may
reuse that reel's stored plan: its shots are re-addressed to the long script's ids by the
text of the lines and actions and go into the long plan as they are.
"""

from typing import Any

Doc = dict[str, Any]


def of(script: Doc) -> list[Doc]:
    """The script's parts, in order; empty for a script without them."""
    parts: list[Doc] = script.get("parts", [])
    return parts


def owner(script: Doc) -> dict[str, str]:
    """Beat id -> the id of the part holding it."""
    return {beat: part["id"] for part in of(script) for beat in part["beats"]}


def spans(plan: Doc, script: Doc) -> list[tuple[Doc, list[Doc]]]:
    """Each part with its shots, in plan order (a part with no shot has an empty list)."""
    owners = owner(script)
    return [
        (part, [s for s in plan["shots"] if owners.get(s["beat_id"]) == part["id"]])
        for part in of(script)
    ]


def sub_script(script: Doc, part: Doc) -> Doc:
    """The script cut down to one part's beats."""
    beats = set(part["beats"])
    return {**script, "beats": [b for b in script["beats"] if b["id"] in beats]}


def _end(shot: Doc) -> float:
    return float(shot["start_s"] + shot["length_s"])


def stamp(plan: Doc, script: Doc, breaks: list[str], kept_from: dict[str, str]) -> None:
    """Write the plan's `parts` (where each starts and how long it runs) and its `breaks`
    (before the named parts) from its shots. `kept_from`: part id -> reused plan id."""
    stamped, starts = [], {}
    for part, shots in spans(plan, script):
        if not shots:
            continue
        start = shots[0]["start_s"]
        starts[part["id"]] = start
        entry = {
            "id": part["id"],
            "kind": part["kind"],
            "start_s": start,
            "length_s": round(_end(shots[-1]) - start, 3),
        }
        if part["id"] in kept_from:
            entry["from_plan"] = kept_from[part["id"]]
        stamped.append(entry)
    plan["parts"] = stamped
    plan["breaks"] = [{"part_id": p, "at_s": starts.get(p, 0)} for p in breaks]


def _said(text: str) -> str:
    return " ".join(text.split()).casefold()


def readdress(script: Doc, part: Doc, reel_script: Doc, reel_plan: Doc) -> list[Doc]:
    """The reel plan's shots in the long script's ids, for the part kept from that reel.

    A reel line maps to the part's line of the same speaker and text; a reel action to the
    part's action of the same text (one the long script dropped leaves the shot). The part's
    lines and payoffs must all be in the reel's shots, and its people in the long cast.
    Raises ValueError naming what does not fit."""
    beats = sub_script(script, part)["beats"]
    long_events = [(b["id"], e) for b in beats for e in b["events"]]
    used: set[str] = set()

    def match(event: Doc) -> tuple[str, str] | None:
        for beat_id, e in long_events:
            if e["id"] in used or e["kind"] != event["kind"]:
                continue
            same = e["kind"] != "line" or e["speaker"] == event["speaker"]
            if same and _said(e["text"]) == _said(event["text"]):
                used.add(e["id"])
                return e["id"], beat_id
        return None

    mapped: dict[str, tuple[str, str] | None] = {
        e["id"]: match(e) for b in reel_script["beats"] for e in b["events"]
    }
    where = f"reuse of {reel_plan['id']} for part {part['id']}"
    for b in reel_script["beats"]:
        for e in b["events"]:
            if e["kind"] == "line" and mapped[e["id"]] is None:
                raise ValueError(f"{where}: reel line {e['id']} ({e['text']!r}) is not in the part")
    cast = {c["id"] for c in script["cast"]}
    shots, beat_id = [], beats[0]["id"]
    for shot in reel_plan["shots"]:
        lines = [mapped[i] for i in shot.get("line_ids", []) if mapped.get(i)]
        actions = [mapped[i] for i in shot.get("action_ids", []) if mapped.get(i)]
        hits = [m for m in (*lines, *actions) if m is not None]
        beat_id = hits[0][1] if hits else beat_id
        people = [f["who"] for f in shot["frame"]] + [m["who"] for m in shot.get("moves", [])]
        strangers = sorted(set(people) - cast)
        if strangers:
            raise ValueError(f"{where}: shot {shot['id']} frames {', '.join(strangers)}, not cast")
        new = {k: v for k, v in shot.items() if k not in ("line_ids", "action_ids", "cost")}
        new.update(id=f"{part['id']}.{shot['id']}", beat_id=beat_id)
        if lines:
            new["line_ids"] = [m[0] for m in lines if m]
        if actions:
            new["action_ids"] = [m[0] for m in actions if m]
        if new.get("transition") in ("end", "match_cut"):
            new["transition"] = "cut"  # the reel's end or loop is a cut inside the episode
        shots.append(new)
    shown = {i for s in shots for i in (*s.get("line_ids", []), *s.get("action_ids", []))}
    needed = [e["id"] for _, e in long_events if e["kind"] == "line" or e.get("payoff")]
    missing = [i for i in needed if i not in shown]
    if missing:
        raise ValueError(f"{where}: the reel's shots lack {', '.join(missing)} of the part")
    return shots


def splice(shots: list[Doc], script: Doc, kept: dict[str, list[Doc]]) -> list[Doc]:
    """The model's shots with each kept part's shots in place of its own, part by part,
    then timed again one after another. Without kept parts the shots stay as they are."""
    if not kept:
        return shots
    owners = owner(script)
    out: list[Doc] = []
    for part in of(script):
        if part["id"] in kept:
            out += kept[part["id"]]
        else:
            out += [s for s in shots if owners.get(s["beat_id"]) == part["id"]]
    out += [s for s in shots if s["beat_id"] not in owners]  # the contract names them
    timed, at = [], 0.0
    for shot in out:
        timed.append({**shot, "start_s": round(at, 3)})
        at += shot["length_s"]
    return timed
