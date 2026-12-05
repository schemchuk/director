"""The director bot (T12): a fake Telegram, buttons, voice "так", expiry, a foreign chat."""

import json
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from brain.claude import ClaudeError, Job
from brain.telegram import Buttons, Config, Telegram, TelegramError, Update
from brain.transcribe import TranscribeError
from jsonschema import Draft202012Validator

from director import bot
from director.cli import main

PROMPTS = Path(__file__).parents[1] / "prompts"
T0 = datetime(2026, 12, 5, 9, 0, tzinfo=UTC)
CHAT = 4242


class FakeChat:
    def __init__(self) -> None:
        self.sent: list[tuple[str, Buttons | None]] = []
        self.edits: list[tuple[int, str]] = []
        self.toasts: list[str] = []
        self.next_id = 100
        self.closed = False

    def send_message(self, text: str, buttons: Buttons | None = None) -> int:
        self.sent.append((text, buttons))
        self.next_id += 1
        return self.next_id

    def edit_message(self, message_id: int, text: str, buttons: Buttons | None = None) -> None:
        self.edits.append((message_id, text))

    def answer_button(self, callback_id: str, text: str = "") -> None:
        self.toasts.append(text)

    def download(self, file_id: str, target: Path) -> Path:
        target.write_bytes(b"ogg")
        return target

    def close(self) -> None:
        self.closed = True


class FakeWhisper:
    def __init__(self, text: str = "так", fail: bool = False) -> None:
        self.text, self.fail = text, fail

    def transcribe(self, audio: Path, duration: int = 0) -> str:
        assert audio.read_bytes() == b"ogg"
        if self.fail:
            raise TranscribeError("у голосовому нічого не розчув")
        return self.text


class FakeModel:
    def __init__(self, answer: dict[str, Any] | None = None, fail: bool = False) -> None:
        self.answer = answer or {"reading": "question", "reply": "Коштує 0 грн."}
        self.fail = fail
        self.asked: list[tuple[Job, dict[str, Any]]] = []

    def ask(self, job: Job, task: str) -> dict[str, Any]:
        self.asked.append((job, json.loads(task)))
        if self.fail:
            raise ClaudeError("timeout")
        return self.answer


class Clock:
    def __init__(self) -> None:
        self.now = T0

    def __call__(self) -> datetime:
        return self.now


def make(
    tmp_path: Path, model: FakeModel | None = None, whisper: FakeWhisper | None = None
) -> tuple[bot.Bot, FakeChat, Clock]:
    chat, clock = FakeChat(), Clock()
    b = bot.Bot(
        chat=chat,
        store=bot.Proposals(tmp_path),
        asker=model or FakeModel(),
        transcriber=whisper or FakeWhisper(),
        clock=clock,
        work=tmp_path / "voice",
    )
    return b, chat, clock


def propose(b: bot.Bot, chat: FakeChat, title: str = "Купити рушій") -> bot.Proposal:
    return bot.send_proposal(chat, b.store, title, "Що: рушій. Ціна: 10 $/міс.", now=T0)


def text(body: str, reply_to: int | None = None, update_id: int = 1) -> Update:
    return Update(update_id=update_id, kind="text", text=body, reply_to=reply_to)


def press(data: str) -> Update:
    return Update(update_id=2, kind="button", callback_id="cb", data=data)


def test_proposal_goes_out_with_buttons_and_is_kept(tmp_path: Path) -> None:
    b, chat, _ = make(tmp_path)
    p = propose(b, chat)
    body, buttons = chat.sent[-1]
    assert "Купити рушій" in body and "7 днів" in body
    assert buttons == [[("так", f"yes:{p.id}"), ("ні", f"no:{p.id}")]]
    stored = b.store.get(p.id)
    assert stored is not None and stored.is_open and stored.message_id == p.message_id


@pytest.mark.parametrize(("data", "status"), [("yes", bot.YES), ("no", bot.NO)])
def test_button_closes_the_proposal(tmp_path: Path, data: str, status: str) -> None:
    b, chat, _ = make(tmp_path)
    p = propose(b, chat)
    b.handle(press(f"{data}:{p.id}"))
    stored = b.store.get(p.id)
    assert stored is not None and stored.status == status and stored.how == "button"
    assert chat.edits and chat.edits[-1][0] == p.message_id
    assert bot.STATUS_LINE[status] in chat.edits[-1][1]
    b.handle(press(f"yes:{p.id}"))  # a second press changes nothing
    assert chat.toasts[-1] == "вже закрита"
    assert b.store.get(p.id).status == status  # type: ignore[union-attr]


def test_unknown_button_is_refused(tmp_path: Path) -> None:
    b, chat, _ = make(tmp_path)
    b.handle(press("yes:p-nothing"))
    b.handle(press("../../etc:x"))
    assert chat.toasts == ["не знаю такої пропозиції"] * 2


def test_voice_tak_says_yes(tmp_path: Path) -> None:
    b, chat, _ = make(tmp_path, whisper=FakeWhisper("Так."))
    p = propose(b, chat)
    b.handle(Update(update_id=3, kind="voice", file_id="f1", duration=2))
    stored = b.store.get(p.id)
    assert stored is not None and stored.status == bot.YES and stored.how == "voice"
    assert any("почув: «Так.»" in s for s, _ in chat.sent)
    assert not list((tmp_path / "voice").iterdir())  # the audio is not kept


def test_voice_not_heard_keeps_it_open(tmp_path: Path) -> None:
    b, chat, _ = make(tmp_path, whisper=FakeWhisper(fail=True))
    p = propose(b, chat)
    b.handle(Update(update_id=3, kind="voice", file_id="f1", duration=2))
    assert b.store.get(p.id).is_open  # type: ignore[union-attr]
    assert "голосове не розібрав" in chat.sent[-1][0]


@pytest.mark.parametrize(
    ("said", "verdict"), [("так", "yes"), ("Ок!", "yes"), ("ні", "no"), ("Не треба.", "no")]
)
def test_plain_words_need_no_model(tmp_path: Path, said: str, verdict: str) -> None:
    model = FakeModel()
    b, chat, _ = make(tmp_path, model=model)
    p = propose(b, chat)
    b.handle(text(said))
    assert b.store.get(p.id).status == verdict  # type: ignore[union-attr]
    assert not model.asked


def test_question_is_answered_and_stays_open(tmp_path: Path) -> None:
    model = FakeModel({"reading": "question", "reply": "Ціна 10 $ на місяць."})
    b, chat, _ = make(tmp_path, model=model)
    p = propose(b, chat)
    b.handle(text("а скільки це коштує на рік?"))
    job, task = model.asked[0]
    assert job.name == "bot-answer" and not job.tools
    assert task["proposal"]["title"] == "Купити рушій"
    stored = b.store.get(p.id)
    assert stored is not None and stored.is_open and stored.questions[0]["a"].startswith("Ціна")
    assert "Ціна 10 $" in chat.sent[-1][0] and "ще відкрита" in chat.sent[-1][0]
    b.handle(text("а якщо не сподобається?"))
    assert model.asked[1][1]["earlier_questions"][0]["q"] == "а скільки це коштує на рік?"


def test_model_reads_a_longer_yes(tmp_path: Path) -> None:
    b, chat, _ = make(tmp_path, model=FakeModel({"reading": "yes", "reply": "Беру."}))
    p = propose(b, chat)
    b.handle(text("так, бери, тільки без річної підписки"))
    assert b.store.get(p.id).status == bot.YES  # type: ignore[union-attr]


def test_model_failure_keeps_it_open(tmp_path: Path) -> None:
    b, chat, _ = make(tmp_path, model=FakeModel(fail=True))
    p = propose(b, chat)
    b.handle(text("хм, подумаю"))
    assert b.store.get(p.id).is_open  # type: ignore[union-attr]
    assert "не зміг прочитати" in chat.sent[-1][0]


def test_several_open_need_a_reply(tmp_path: Path) -> None:
    b, chat, _ = make(tmp_path)
    first = propose(b, chat, "Перша")
    second = propose(b, chat, "Друга")
    b.handle(text("так"))
    assert b.store.get(first.id).is_open and b.store.get(second.id).is_open  # type: ignore[union-attr]
    assert "реплаєм" in chat.sent[-1][0]
    b.handle(text("ні", reply_to=second.message_id))
    assert b.store.get(second.id).status == bot.NO  # type: ignore[union-attr]
    assert b.store.get(first.id).is_open  # type: ignore[union-attr]


def test_no_open_proposal(tmp_path: Path) -> None:
    b, chat, _ = make(tmp_path)
    b.handle(text("так"))
    assert "немає" in chat.sent[-1][0]
    b.handle(text("/help"))
    assert chat.sent[-1][0] == bot.HELP


def test_forwarded_message_is_not_an_answer(tmp_path: Path) -> None:
    b, chat, _ = make(tmp_path)
    p = propose(b, chat)
    b.handle(Update(update_id=5, kind="text", text="так", forwarded=True))
    assert b.store.get(p.id).is_open  # type: ignore[union-attr]


def test_expiry_after_seven_days_is_no(tmp_path: Path) -> None:
    b, chat, clock = make(tmp_path)
    p = propose(b, chat)
    clock.now = T0 + timedelta(days=6, hours=23)
    assert b.expire() == 0
    clock.now = T0 + timedelta(days=7)
    assert b.expire() == 1
    stored = b.store.get(p.id)
    assert stored is not None and stored.status == bot.EXPIRED and stored.how == "expiry"
    assert "7 днів без відповіді" in chat.edits[-1][1]
    b.handle(press(f"yes:{p.id}"))  # too late
    assert b.store.get(p.id).status == bot.EXPIRED  # type: ignore[union-attr]


def test_report_has_no_buttons(tmp_path: Path) -> None:
    chat = FakeChat()
    bot.send_report(chat, "Звіт: 2 уроки.\n")
    assert chat.sent == [("Звіт: 2 уроки.", None)]
    with pytest.raises(bot.BotError):
        bot.send_report(chat, "  ")


# --- the real client over a fake Telegram ---------------------------------------------------


def _msg(chat_id: int, update_id: int, body: str) -> dict[str, Any]:
    return {
        "update_id": update_id,
        "message": {"message_id": update_id, "date": 0, "chat": {"id": chat_id}, "text": body},
    }


def test_foreign_chat_is_ignored_through_serve(tmp_path: Path) -> None:
    calls: list[str] = []
    stop = threading.Event()
    batches = [
        [_msg(999, 10, "так"), _msg(CHAT, 11, "/open")],
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        method = request.url.path.rsplit("/", 1)[-1]
        calls.append(method)
        if method == "getUpdates":
            if not batches:
                stop.set()
                return httpx.Response(200, json={"ok": True, "result": []})
            return httpx.Response(200, json={"ok": True, "result": batches.pop(0)})
        if method == "sendMessage":
            body = json.loads(request.content)
            assert body["chat_id"] == CHAT  # every send goes to his chat
            return httpx.Response(200, json={"ok": True, "result": {"message_id": 7}})
        return httpx.Response(200, json={"ok": True, "result": True})

    telegram = Telegram(Config(token="T", chat_id=CHAT), transport=httpx.MockTransport(handler))
    store = bot.Proposals(tmp_path)
    p = bot.send_proposal(telegram, store, "Тест", "Текст", now=T0)
    b = bot.Bot(telegram, store, FakeModel(), FakeWhisper(), clock=lambda: T0, work=tmp_path)
    offset_file = tmp_path / "bot.json"
    bot.serve(b, lambda offset: telegram.get_updates(offset, timeout=0), stop, offset_file)
    assert store.get(p.id).is_open  # type: ignore[union-attr]  # the stranger's "так" is dropped
    assert calls.count("sendMessage") == 2  # the proposal and the /open list
    assert json.loads(offset_file.read_text())["offset"] == 12


def test_serve_survives_a_broken_update(tmp_path: Path) -> None:
    b, chat, _ = make(tmp_path)
    stop = threading.Event()

    def boom(update: Update) -> None:
        raise ValueError("boom")

    b.handle = boom  # type: ignore[method-assign]

    def poll(offset: int | None) -> tuple[list[Update], int]:
        if offset == 6:
            stop.set()
            return [], 6
        return [text("x", update_id=5)], 6

    bot.serve(b, poll, stop, tmp_path / "bot.json")
    assert "щось зламалось" in chat.sent[-1][0]


def test_serve_waits_after_a_failed_poll(tmp_path: Path) -> None:
    b, _, _ = make(tmp_path)
    stop = threading.Event()
    waits: list[float] = []

    def wait(timeout: float | None = None) -> bool:
        waits.append(timeout or 0)
        stop.set()
        return True

    stop.wait = wait  # type: ignore[method-assign]

    def poll(offset: int | None) -> tuple[list[Update], int]:
        raise TelegramError("getUpdates: ConnectError")

    bot.serve(b, poll, stop, tmp_path / "bot.json")
    assert waits == [bot.RETRY_PAUSE]


# --- prompt, CLI ----------------------------------------------------------------------------


def test_answer_schema_is_valid() -> None:
    schema = json.loads((PROMPTS / "bot-answer.schema.json").read_text("utf-8"))
    Draft202012Validator.check_schema(schema)
    assert "$schema" not in schema and "$ref" not in json.dumps(schema)
    assert (PROMPTS / "bot-answer.md").is_file()


def test_cli_send_and_status(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("DIRECTOR_STATE", str(tmp_path))
    chat = FakeChat()
    body = tmp_path / "p.txt"
    body.write_text("Що: рушій.\n", encoding="utf-8")
    assert main(["send", "proposal", "--title", "Рушій", str(body)], chat=lambda: chat) == 0
    proposal_id = capsys.readouterr().out.strip()
    assert chat.closed and chat.sent[-1][1] is not None
    assert main(["bot", "proposals", proposal_id]) == 4
    store = bot.Proposals(tmp_path)
    p = store.get(proposal_id)
    assert p is not None
    p.status = bot.YES
    store.save(p)
    assert main(["bot", "proposals", proposal_id]) == 0
    capsys.readouterr()
    assert main(["bot", "proposals", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["status"] == "yes"
    assert main(["bot", "proposals", "p-none"]) == 2
    report = tmp_path / "r.txt"
    report.write_text("Звіт", encoding="utf-8")
    assert main(["send", "report", str(report)], chat=lambda: chat) == 0
    assert chat.sent[-1] == ("Звіт", None)


def test_cli_send_without_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DIRECTOR_ENV", str(tmp_path / "missing"))
    monkeypatch.delenv("BRAIN_BOT_TOKEN", raising=False)
    monkeypatch.delenv("BRAIN_CHAT_ID", raising=False)
    report = tmp_path / "r.txt"
    report.write_text("Звіт", encoding="utf-8")
    assert main(["send", "report", str(report)]) == 2
