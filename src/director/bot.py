"""The director bot (T12, ADR 008, spec F8): reports and proposals for him in Telegram.

Built on the brain package's Telegram client and whisper (`brain.telegram`,
`brain.transcribe`). The client serves one chat (`BRAIN_CHAT_ID`): anything from another
chat is dropped before it reaches this module. The token and chat id are read from the
environment, falling back to `env_file()` (`DIRECTOR_ENV`, default
`~/.config/director/env`).

- `send_report`: a short message, no buttons.
- `send_proposal`: a message with "так / ні" buttons, kept as a file under
  `state_dir()/proposals/` so the sender (the CLI, T13, T14) and the service share it.
- The service (`serve`, systemd user unit in `deploy/`) long-polls: a button press, a word
  or a voice note answers a proposal. A plain "так" or "ні" is read here; anything longer
  goes to the model (`prompts/bot-answer.md`, no tools), which reads it as yes, no or a
  question and answers the question. A proposal open 7 days is closed as no.

Nothing waits on him but proposals; "ні", silence and expiry all mean the thing is not done.
"""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import signal
import tempfile
import threading
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Protocol

from brain.claude import ClaudeError, Job
from brain.telegram import Buttons, TelegramError, Update
from brain.transcribe import TranscribeError, Transcriber

from director.direct import Asker

log = logging.getLogger("director.bot")

EXPIRY = timedelta(days=7)
RETRY_PAUSE = 30.0  # seconds after a failed poll
JOB = Job("bot-answer")
Verdict = Literal["yes", "no"]
OPEN, YES, NO, EXPIRED = "open", "yes", "no", "expired"

# A whole message that is one of these is an answer; anything else goes to the model.
YES_WORDS = frozenset(
    {"так", "та так", "да", "ага", "угу", "ок", "окей", "добре", "давай", "згоден", "згодна",
     "погоджую", "yes", "ok", "👍"}
)  # fmt: skip
NO_WORDS = frozenset(
    {"ні", "нє", "не", "не треба", "не хочу", "ні не треба", "відмовляю", "no", "👎"}
)  # fmt: skip

HELP = (
    "Я бот режисера. Шлю звіти навчання і пропозиції.\n"
    "На пропозицію відповідай кнопкою, словом («так» / «ні») або голосом; "
    "можна й спитати про неї. Коли відкритих кілька, відповідай реплаєм на потрібну.\n"
    "Без відповіді за 7 днів пропозиція закривається як «ні».\n"
    "/open: відкриті пропозиції."
)
COMMANDS = [("open", "відкриті пропозиції"), ("help", "що я вмію")]


class BotError(RuntimeError):
    """A proposal or a message the bot cannot take."""


def state_dir() -> Path:
    value = os.environ.get("DIRECTOR_STATE")
    if value:
        return Path(value).expanduser()
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "director"


def env_file() -> Path:
    value = os.environ.get("DIRECTOR_ENV")
    if value:
        return Path(value).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "director" / "env"


class Chat(Protocol):
    """What the bot needs from Telegram: `brain.telegram.Telegram` in life, a fake in tests."""

    def send_message(self, text: str, buttons: Buttons | None = None) -> int: ...
    def edit_message(self, message_id: int, text: str, buttons: Buttons | None = None) -> None: ...
    def answer_button(self, callback_id: str, text: str = "") -> None: ...
    def download(self, file_id: str, target: Path) -> Path: ...


def now_utc() -> datetime:
    return datetime.now(UTC)


# --- proposals ------------------------------------------------------------------------------


@dataclass
class Proposal:
    id: str
    title: str
    text: str
    created: str  # ISO time, UTC
    message_id: int = 0
    status: str = OPEN  # open, yes, no, expired
    answered_at: str = ""
    how: str = ""  # button, text, voice, expiry
    questions: list[dict[str, str]] = field(default_factory=list)

    @property
    def is_open(self) -> bool:
        return self.status == OPEN

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> Proposal:
        known = {f: raw[f] for f in cls.__dataclass_fields__ if f in raw}
        return cls(**known)


class Proposals:
    """One JSON file per proposal; written whole through a temporary file."""

    def __init__(self, root: Path | None = None) -> None:
        self.dir = (root or state_dir()) / "proposals"

    def path(self, proposal_id: str) -> Path:
        if not re.fullmatch(r"[a-z0-9-]{1,40}", proposal_id):
            raise BotError(f"not a proposal id: {proposal_id!r}")
        return self.dir / f"{proposal_id}.json"

    def save(self, proposal: Proposal) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        _write_json(self.path(proposal.id), proposal.as_dict())

    def get(self, proposal_id: str) -> Proposal | None:
        try:
            path = self.path(proposal_id)
        except BotError:
            return None
        if not path.is_file():
            return None
        return Proposal.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def all(self) -> list[Proposal]:
        if not self.dir.is_dir():
            return []
        found = [self.get(p.stem) for p in self.dir.glob("*.json")]
        return sorted((p for p in found if p), key=lambda p: (p.created, p.id))

    def open(self) -> list[Proposal]:
        return [p for p in self.all() if p.is_open]


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        json.dump(data, out, ensure_ascii=False, indent=2)
        out.write("\n")
    os.replace(tmp, path)


def new_id(now: datetime) -> str:
    return f"p-{now:%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"


def buttons(proposal_id: str) -> Buttons:
    return [[("так", f"yes:{proposal_id}"), ("ні", f"no:{proposal_id}")]]


def proposal_text(p: Proposal) -> str:
    return (
        f"Пропозиція: {p.title}\n\n{p.text.strip()}\n\n"
        "Відповідай кнопкою, словом чи голосом. Без відповіді за 7 днів це «ні»."
    )


STATUS_LINE = {
    YES: "Відповідь: так.",
    NO: "Відповідь: ні.",
    EXPIRED: "Минуло 7 днів без відповіді: ні.",
}


def closed_text(p: Proposal) -> str:
    return f"Пропозиція: {p.title}\n\n{p.text.strip()}\n\n{STATUS_LINE[p.status]}"


def send_report(chat: Chat, text: str) -> int:
    if not text.strip():
        raise BotError("empty report")
    return chat.send_message(text.strip())


def send_proposal(
    chat: Chat, store: Proposals, title: str, text: str, now: datetime | None = None
) -> Proposal:
    if not title.strip() or not text.strip():
        raise BotError("a proposal needs a title and a text")
    created = now or now_utc()
    proposal = Proposal(
        id=new_id(created), title=title.strip(), text=text.strip(), created=created.isoformat()
    )
    proposal.message_id = chat.send_message(proposal_text(proposal), buttons(proposal.id))
    store.save(proposal)
    return proposal


def read_answer(text: str) -> Verdict | None:
    """Yes or no when the whole message is a plain answer; None for anything else."""
    words = " ".join(re.sub(r"[^\w\s👍👎]", " ", text.lower()).split())
    if words in YES_WORDS:
        return "yes"
    if words in NO_WORDS:
        return "no"
    return None


# --- the bot --------------------------------------------------------------------------------


@dataclass
class Bot:
    chat: Chat
    store: Proposals
    asker: Asker
    transcriber: Transcriber
    clock: Callable[[], datetime] = now_utc
    work: Path = field(default_factory=lambda: state_dir() / "voice")

    def handle(self, update: Update) -> None:
        if update.forwarded:
            return  # someone else's words are not his answer
        if update.kind == "button":
            self.on_button(update)
        elif update.kind == "voice":
            self.on_voice(update)
        elif update.kind == "text":
            self.on_text(update, update.text, "text")

    def on_button(self, update: Update) -> None:
        verdict, _, proposal_id = update.data.partition(":")
        proposal = self.store.get(proposal_id)
        if verdict not in (YES, NO) or proposal is None:
            self.chat.answer_button(update.callback_id, "не знаю такої пропозиції")
            return
        if not proposal.is_open:
            self.chat.answer_button(update.callback_id, "вже закрита")
            return
        self.close(proposal, YES if verdict == YES else NO, "button")
        self.chat.answer_button(update.callback_id, "так" if verdict == YES else "ні")

    def on_voice(self, update: Update) -> None:
        self.work.mkdir(parents=True, exist_ok=True)
        audio = self.work / f"{update.update_id}.oga"
        try:
            self.chat.download(update.file_id, audio)
            text = self.transcriber.transcribe(audio, update.duration)
        except (TelegramError, TranscribeError) as exc:
            self.chat.send_message(f"голосове не розібрав: {exc}")
            return
        finally:
            audio.unlink(missing_ok=True)
        self.chat.send_message(f"почув: «{text}»")
        self.on_text(update, text, "voice")

    def on_text(self, update: Update, text: str, how: str) -> None:
        command = text.strip().split("@")[0].lower()
        if command in ("/start", "/help"):
            self.chat.send_message(HELP)
            return
        if command == "/open":
            self.chat.send_message(self.open_list())
            return
        proposal = self.target(update)
        if proposal is None:
            return
        verdict = read_answer(text)
        if verdict is not None:
            self.close(proposal, verdict, how)
            self.chat.send_message(f"«{proposal.title}»: {'так' if verdict == YES else 'ні'}.")
            return
        self.read_by_model(proposal, text, how)

    def target(self, update: Update) -> Proposal | None:
        """The proposal he answered: the one he replied to, else the only open one."""
        open_now = self.store.open()
        if update.reply_to is not None:
            for p in self.store.all():
                if p.message_id == update.reply_to:
                    if p.is_open:
                        return p
                    self.chat.send_message(f"«{p.title}» вже закрита ({STATUS_LINE[p.status]})")
                    return None
        if len(open_now) == 1:
            return open_now[0]
        if not open_now:
            self.chat.send_message("Відкритих пропозицій немає. " + HELP.splitlines()[0])
        else:
            self.chat.send_message(
                f"Відкритих пропозицій {len(open_now)}: відповідай реплаєм на потрібну.\n\n"
                + self.open_list()
            )
        return None

    def read_by_model(self, proposal: Proposal, text: str, how: str) -> None:
        task = json.dumps(
            {
                "proposal": {"title": proposal.title, "text": proposal.text},
                "earlier_questions": proposal.questions,
                "his_message": text,
                "heard_by_voice": how == "voice",
            },
            ensure_ascii=False,
            indent=2,
        )
        try:
            answer = self.asker.ask(JOB, task)
        except ClaudeError as exc:
            self.chat.send_message(f"не зміг прочитати відповідь ({exc}). Скажи «так» чи «ні».")
            return
        reading = answer.get("reading")
        if reading in (YES, NO):
            self.close(proposal, YES if reading == YES else NO, how)
            self.chat.send_message(f"«{proposal.title}»: {'так' if reading == YES else 'ні'}.")
            return
        reply = str(answer.get("reply") or "").strip() or "Питання записав, пропозиція відкрита."
        proposal.questions.append({"at": self.clock().isoformat(), "q": text, "a": reply})
        self.store.save(proposal)
        self.chat.send_message(f"{reply}\n\n(«{proposal.title}» ще відкрита: так чи ні?)")

    def close(self, proposal: Proposal, status: str, how: str) -> None:
        proposal.status = status
        proposal.how = how
        proposal.answered_at = self.clock().isoformat()
        self.store.save(proposal)
        if proposal.message_id:
            try:
                self.chat.edit_message(proposal.message_id, closed_text(proposal))
            except TelegramError as exc:
                log.warning("edit %s: %s", proposal.id, exc)

    def expire(self) -> int:
        """Close every proposal open longer than `EXPIRY` as no; how many were closed."""
        now = self.clock()
        closed = 0
        for proposal in self.store.open():
            if now - datetime.fromisoformat(proposal.created) >= EXPIRY:
                self.close(proposal, EXPIRED, "expiry")
                closed += 1
        return closed

    def open_list(self) -> str:
        open_now = self.store.open()
        if not open_now:
            return "Відкритих пропозицій немає."
        return "\n".join(f"- {p.title} ({p.created[:10]})" for p in open_now)


# --- the service ----------------------------------------------------------------------------


Poll = Callable[[int | None], tuple[list[Update], int]]


def load_offset(path: Path) -> int | None:
    if not path.is_file():
        return None
    value = json.loads(path.read_text(encoding="utf-8")).get("offset")
    return value if isinstance(value, int) else None


def serve(bot: Bot, poll: Poll, stop: threading.Event, offset_file: Path) -> None:
    """Expire, poll and handle until `stop` is set. The offset is saved before an update is
    handled, so one that breaks the bot is not delivered again and again."""
    offset = load_offset(offset_file)
    while not stop.is_set():
        try:
            bot.expire()
        except Exception:
            log.exception("expiry")
        try:
            updates, next_offset = poll(offset)
        except TelegramError as exc:
            log.warning("poll: %s", exc)
            stop.wait(RETRY_PAUSE)
            continue
        for update in updates:
            _write_json(offset_file, {"offset": update.update_id + 1})
            try:
                bot.handle(update)
            except Exception:
                log.exception("update %s", update.update_id)
                try:
                    bot.chat.send_message("щось зламалось, деталі в журналі сервісу")
                except TelegramError:
                    pass
        offset = next_offset
        _write_json(offset_file, {"offset": offset})


def quiet() -> None:
    """httpx logs every request URL at INFO, and the bot token is part of that URL."""
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)


def run_service(signals: Sequence[int] = (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)) -> int:
    from brain.telegram import Telegram, load_config
    from brain.transcribe import Whisper

    from director.direct import claude

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    quiet()
    try:
        config = load_config(env_file())
    except TelegramError as exc:
        log.error("%s", exc)
        return 2
    stop = threading.Event()
    for signum in signals:
        signal.signal(signum, lambda *_: stop.set())
    root = state_dir()
    with Telegram(config) as telegram:
        log.info("bot @%s, state %s", telegram.get_me(), root)
        telegram.set_commands(COMMANDS)
        bot = Bot(
            chat=telegram,
            store=Proposals(root),
            asker=claude(),
            transcriber=Whisper(),
            work=root / "voice",
        )
        serve(bot, lambda offset: telegram.get_updates(offset), stop, root / "bot.json")
    log.info("stopped")
    return 0


def telegram_chat() -> Any:
    """The real client for one-off sends (CLI, T13, T14); the caller closes it."""
    from brain.telegram import Telegram, load_config

    return Telegram(load_config(env_file()))
