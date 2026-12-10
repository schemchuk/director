import re
from pathlib import Path

import pytest

from director import contracts, knowledge

NOTES = knowledge.craft()
SHOT = contracts.schema(contracts.Contract("shotplan", 1))["$defs"]["shot"]["properties"]
# Contract words a note may name in backticks: shot fields and their values, script terms.
CONTRACT_WORDS = (
    set(SHOT)
    | {v for f in ("size", "angle", "move", "transition") for v in SHOT[f]["enum"]}
    | {"left", "center", "right"}
    | {"script/v1", "shotplan/v1", "payoff: true", "role: hook"}
)


def test_craft_covers_what_the_direct_prompt_needs() -> None:
    assert {
        "cuts",
        "dialogue-and-reactions",
        "hooks",
        "shot-list",
        "silent-payoffs",
        "vertical-frame",
        "walks-and-places",
    } <= {n.id for n in NOTES}


@pytest.mark.parametrize("note", NOTES, ids=lambda n: n.id)
def test_every_note_credits_its_source(note: knowledge.CraftNote) -> None:
    """Seed notes name their MIT source; a note learned from the web names its URL (T10)."""
    assert note.title
    assert "MIT" in note.source or re.search(r"https?://\S+", note.source)


@pytest.mark.parametrize("note", NOTES, ids=lambda n: n.id)
def test_notes_name_only_words_of_the_contract(note: knowledge.CraftNote) -> None:
    named = set(re.findall(r"`([^`]+)`", note.text))
    assert named <= CONTRACT_WORDS, named - CONTRACT_WORDS


@pytest.mark.parametrize("note", NOTES, ids=lambda n: n.id)
def test_notes_stay_short_enough_for_the_prompt(note: knowledge.CraftNote) -> None:
    assert len(note.text) < 6000


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("No title\n\nSource: x\n\nbody", "opens with `# Title`"),
        ("# Title\n\nbody only", "`Source:` paragraph"),
        ("# Title\n\nSource: x (MIT)", "no text"),
    ],
)
def test_a_broken_note_is_refused(tmp_path: Path, text: str, problem: str) -> None:
    path = tmp_path / "bad.md"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(knowledge.KnowledgeError, match=re.escape(problem)):
        knowledge.load_craft(path)
