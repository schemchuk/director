"""Skills (T14, spec F7, ADR 007): find a skill for a need, check it, vendor it or propose it.

`add` takes a git repository (an `https://` URL or a local folder) and the folder of the
skill in it (the one holding `SKILL.md`), pins it to a commit and checks it:

1. license: a license file (in the skill's folder, else the repository root) that reads as
   MIT, Apache-2.0, BSD or CC0; anything else is refused;
2. static scan: binaries, links, invisible characters, install hooks, secrets, network calls
   in scripts or piped into a shell (refused); scripts without network calls (noted, shown
   to the review); a key, an account or a paid plan (a need: proposal, nothing installed);
3. model review (`prompts/skill-review.md`, no tools): hidden instructions (refused) or a
   paid need (proposal).

A clean skill is copied into `plugin/skills/vendor/<name>/` with its license, gets a line
in `skills.lock.yaml` (source, commit, license, digest of its files) and is kept as one
commit on a clean `main`, pushed, if the test suite passes; else everything goes back.
`find` (`prompts/skill-find.md`, web search and fetch only) names candidates for a need;
free ones go through `add` in turn until one is kept, else a paid one becomes a proposal.
Removing a skill is `git revert` of its commit.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

import yaml
from brain.claude import Job

from director import lessons, live
from director.direct import Asker

REVIEW_JOB = Job("skill-review", timeout=15 * 60)
FIND_JOB = Job("skill-find", tools=("WebSearch", "WebFetch"), timeout=30 * 60)
VENDOR = "plugin/skills/vendor"
LOCK = "skills.lock.yaml"
TOUCHED = (VENDOR, LOCK)
LOCK_HEAD = (
    "# Skills vendored into plugin/skills/vendor/ by `director skills add|find` (T14, ADR 007).\n"
    "# Written by the director; per skill: source, pinned commit, license, sha256 of its files.\n"
)
NAME = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")
OWN = {"direct-a-reel"}  # the plugin's own skills
MAX_FILES = 200
MAX_CHARS = 300_000  # what one review can read
MAX_TRIES = 3  # free candidates tried per `find`

LICENSES: list[tuple[str, tuple[str, ...]]] = [
    ("Apache-2.0", ("apache license", "version 2.0")),
    ("MIT", ("permission is hereby granted, free of charge",)),
    ("BSD-3-Clause", ("redistribution and use in source and binary forms", "neither the name")),
    ("BSD-2-Clause", ("redistribution and use in source and binary forms",)),
    ("CC0-1.0", ("cc0",)),
]
LICENSE_FILE = re.compile(r"^(license|licence|copying)(\.(md|txt))?$", re.IGNORECASE)
SCRIPT = {".sh", ".bash", ".zsh", ".py", ".js", ".mjs", ".cjs", ".ts", ".rb", ".pl", ".ps1"}
NET = re.compile(
    r"\b(curl|wget|requests\.|urllib|http\.client|httpx|aiohttp|fetch\(|axios|socket\.|"
    r"Invoke-WebRequest|XMLHttpRequest|nc\s+-)"
)
PIPE_SHELL = re.compile(r"(curl|wget)[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh\b")
SECRET = re.compile(
    r"(ghp_[A-Za-z0-9]{30,}|github_pat_\w{30,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|"
    r"xox[abp]-[A-Za-z0-9-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|\b\d{8,10}:[\w-]{35}\b)"
)
PRIVATE = re.compile(r"(~/\.ssh|id_rsa|\.aws/credentials|\.netrc|/\.env\b|\bcat\s+\.env\b)")
INVISIBLE = re.compile("[​-‏‪-‮⁠-⁤﻿\U000e0000-\U000e007f]")
HOOK_FILES = {"setup.py", "hooks.json", "settings.json", "plugin.json", ".mcp.json"}
INSTALL = re.compile(r'"(preinstall|install|postinstall|prepare)"\s*:')
NEED = re.compile(
    r"([A-Z][A-Z0-9_]*(API_KEY|_TOKEN|_SECRET)\b|\bapi[ -]key\b|\baccess token\b|"
    r"\bsubscription\b|\bsign up\b|\bcredit card\b|\bbilling\b|\bpaid plan\b)",
    re.IGNORECASE,
)


class SkillError(Exception):
    """The skill cannot be checked: bad source, path, name or checkout state."""


@dataclass
class Need:
    """A paid, account or key need, as a proposal shows it."""

    what: str = ""
    why: str = ""
    cost_once: str = ""
    cost_monthly: str = ""
    benefit: str = ""
    setup: str = ""

    def text(self) -> str:
        return (
            f"Що: {self.what}\nНавіщо: {self.why}\nЦіна: разово {self.cost_once or '?'}, "
            f"щомісяця {self.cost_monthly or '?'}\nКористь: {self.benefit}\n"
            f"Як налаштувати: {self.setup}"
        )


@dataclass
class Checked:
    """What became of one skill: kept, refused or needs (a paid need), and why."""

    name: str
    source: str
    path: str
    state: str  # "kept", "refused" or "needs"
    commit: str = ""  # of the source
    license: str = ""
    summary: str = ""
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    need: Need | None = None
    vendored: str = ""  # the commit that vendored it
    warning: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _git(cwd: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=os.environ | {"GIT_TERMINAL_PROMPT": "0"},
        stdin=subprocess.DEVNULL,
        timeout=300,
        check=False,
    )
    if done.returncode != 0:
        raise SkillError(f"git {args[0]} failed: {done.stderr.strip()[-300:]}")
    return done.stdout.strip()


def fetch(source: str, ref: str | None, into: Path) -> str:
    """Clone `source` into `into` at `ref` (default: its head); the commit it is pinned to."""
    if not (source.startswith("https://") or Path(source).is_dir()):
        raise SkillError(f"source must be an https:// git URL or a local folder: {source}")
    _git(into.parent, "clone", "--quiet", "--no-recurse-submodules", "--", source, str(into))
    if ref:
        _git(into, "checkout", "--quiet", ref)
    return _git(into, "rev-parse", "HEAD")


def _relative(path: str) -> str:
    rel = PurePosixPath(path.strip("/") or ".")
    if rel.is_absolute() or ".." in rel.parts:
        raise SkillError(f"path must stay inside the repository: {path}")
    return str(rel)


def frontmatter(skill: Path) -> dict[str, Any]:
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    try:
        head = yaml.safe_load(match.group(1)) if match else None
    except yaml.YAMLError:
        head = None
    if not isinstance(head, dict):
        raise SkillError("SKILL.md has no YAML front matter")
    return head


def license_of(skill: Path, repo: Path) -> tuple[str, Path] | None:
    """The allowed license and its file, from the skill's folder or else the repo root."""
    for folder in (skill, repo):
        for path in sorted(folder.iterdir()):
            if path.is_file() and LICENSE_FILE.match(path.name):
                text = " ".join(path.read_text(encoding="utf-8", errors="replace").lower().split())
                for spdx, marks in LICENSES:
                    if all(m in text for m in marks):
                        return spdx, path
                return None
    return None


def files(skill: Path) -> dict[str, str]:
    """Every file of the skill as text, by relative path; binaries and links refused."""
    found: dict[str, str] = {}
    for path in sorted(skill.rglob("*")):
        rel = path.relative_to(skill).as_posix()
        if ".git" in path.relative_to(skill).parts:
            continue
        if path.is_symlink():
            raise SkillError(f"{rel} is a link; links are not vendored")
        if path.is_file():
            try:
                found[rel] = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                raise SkillError(f"{rel} is not text; binaries cannot be reviewed") from None
    if len(found) > MAX_FILES or sum(map(len, found.values())) > MAX_CHARS:
        raise SkillError(f"too big to review (over {MAX_FILES} files or {MAX_CHARS} chars)")
    return found


def scan(found: dict[str, str]) -> tuple[list[str], list[str], list[str]]:
    """Static scan: (refusals, notes for the review, needs)."""
    refuse: list[str] = []
    notes: list[str] = []
    needs: list[str] = []
    for rel, text in found.items():
        name = PurePosixPath(rel).name
        script = PurePosixPath(rel).suffix in SCRIPT or text.startswith("#!")
        if INVISIBLE.search(text):
            refuse.append(f"{rel}: invisible characters (a hidden instruction can hide there)")
        if SECRET.search(text):
            refuse.append(f"{rel}: something that looks like a secret")
        if PRIVATE.search(text):
            refuse.append(f"{rel}: reaches for private files (keys, credentials, .env)")
        if PIPE_SHELL.search(text):
            refuse.append(f"{rel}: downloads and runs code in a shell")
        if name in HOOK_FILES or (name == "package.json" and INSTALL.search(text)):
            refuse.append(f"{rel}: an install hook or settings file")
        if script and NET.search(text):
            refuse.append(f"{rel}: a script with network calls")
        elif script:
            notes.append(f"{rel}: a script (no network calls found)")
        if hit := NEED.search(text):
            needs.append(f"{rel}: needs {hit.group(0)!r}")
    return refuse, notes, needs


def review_task(name: str, source: str, spdx: str, notes: list[str], found: dict[str, str]) -> str:
    parts = [
        f"# Skill `{name}` from {source}, license {spdx}",
        "# Static notes",
        "\n".join(f"- {n}" for n in notes) or "none",
        "# Its files",
        *(f"## {rel}\n\n````\n{text.rstrip()}\n````" for rel, text in found.items()),
    ]
    return "\n\n".join(parts) + "\n"


def _need(doc: Any) -> Need:
    doc = doc if isinstance(doc, dict) else {}
    return Need(**{k: str(doc.get(k) or "") for k in Need.__dataclass_fields__})


def vendored(root: Path) -> list[dict[str, Any]]:
    """The lock's skills, in the order they were added."""
    path = root / LOCK
    if not path.is_file():
        return []
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return list(doc.get("skills") or [])


def digest(folder: Path) -> str:
    """One sha256 over the vendored files: their paths and contents."""
    sha = hashlib.sha256()
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        sha.update(path.relative_to(folder).as_posix().encode() + b"\0")
        sha.update(hashlib.sha256(path.read_bytes()).hexdigest().encode() + b"\n")
    return sha.hexdigest()


def _restore(root: Path) -> None:
    """Put the vendor folder and the lock back as committed (the checkout was clean before)."""
    tracked = live.git(root, "ls-files", "--", *TOUCHED).splitlines()
    if tracked:
        live.git(root, "checkout", "HEAD", "--", *tracked)
    live.git(root, "clean", "-fdq", "--", *TOUCHED)


def _vendor(root: Path, made: Checked, skill: Path, license_file: Path, need: str) -> None:
    target = root / VENDOR / made.name
    shutil.copytree(skill, target, ignore=shutil.ignore_patterns(".git"))
    if not any(LICENSE_FILE.match(p.name) for p in target.iterdir()):
        shutil.copy2(license_file, target / "LICENSE")
    entry = {
        "name": made.name,
        "source": made.source,
        "path": made.path,
        "commit": made.commit,
        "license": made.license,
        "sha256": digest(target),
        "added": datetime.now(UTC).date().isoformat(),
        "summary": made.summary,
        **({"need": need} if need else {}),
    }
    doc = {"skills": [*vendored(root), entry]}
    body = yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=100)
    (root / LOCK).write_text(LOCK_HEAD + body, encoding="utf-8")


def add(
    asker: Asker,
    source: str,
    path: str = "",
    *,
    ref: str | None = None,
    need: str = "",
    root: Path | None = None,
    suite: lessons.Suite = lessons.pytest_suite,
) -> Checked:
    """Check one skill; vendor it as one pushed commit when clean and the tests pass."""
    root = root or lessons.default_root()
    try:
        remote = lessons.ready(root, "skills")
    except lessons.LessonError as err:
        raise SkillError(str(err)) from None
    rel = _relative(path)
    with tempfile.TemporaryDirectory(prefix="director-skill-") as tmp:
        repo = Path(tmp) / "repo"
        commit = fetch(source, ref, repo)
        skill = repo / rel
        if skill.is_symlink() or not skill.resolve().is_relative_to(repo.resolve()):
            raise SkillError(f"{rel!r} leads outside the repository")
        if not (skill / "SKILL.md").is_file():
            raise SkillError(f"no SKILL.md in {rel!r} of {source}")
        head = frontmatter(skill)
        name = str(head.get("name") or "")
        made = Checked(name, source, rel, "refused", commit)
        if "hooks" in head:
            made.problems.append("SKILL.md declares hooks")
            return made
        if not NAME.match(name) or name in OWN:
            made.problems.append(f"bad or taken skill name {name!r}")
            return made
        if any(e["name"] == name for e in vendored(root)):
            made.problems.append(f"{name!r} is vendored already")
            return made
        found_license = license_of(skill, repo)
        if found_license is None:
            made.problems.append("no license file of MIT, Apache-2.0, BSD or CC0")
            return made
        made.license, license_file = found_license
        try:
            found = files(skill)
        except SkillError as err:
            made.problems.append(str(err))
            return made
        refuse, made.notes, needs = scan(found)
        if head.get("allowed-tools"):
            made.notes.append(f"SKILL.md pre-approves tools: {head['allowed-tools']}")
        if refuse:
            made.problems = refuse
            return made
        answer = asker.ask(REVIEW_JOB, review_task(name, source, made.license, made.notes, found))
        made.summary = " ".join(str(answer.get("summary") or "").split())
        findings = [str(f) for f in answer.get("findings") or []]
        if answer.get("verdict") == "hidden":
            made.problems = findings or ["the review found a hidden instruction"]
            return made
        if answer.get("verdict") == "paid" or needs:
            made.state, made.problems = "needs", needs + findings
            made.need = _need(answer.get("need"))
            made.need.what = made.need.what or f"навичка {name} ({source})"
            return made
        try:
            _vendor(root, made, skill, license_file, need)
            problems = suite(root)
            if problems:
                _restore(root)
                made.problems = problems
                return made
            live.git(root, "add", "--", *TOUCHED)
            trailers = {"Skill-Name": name, "Skill-Source": source, "Skill-Commit": commit}
            subject = f"feat(skill): vendor {name} ({made.license}, {commit[:7]})"
            live.git(
                root,
                "commit",
                "--quiet",
                "-m",
                lessons.commit_message(subject, made.summary or name, trailers),
            )
        except BaseException:
            if live.git(root, "status", "--porcelain"):
                _restore(root)
            raise
    made.state = "kept"
    made.vendored = live.git(root, "rev-parse", "HEAD")
    made.warning = lessons.push(root, remote)
    return made


@dataclass
class Found:
    """One `find`: the need, what the model noted, each candidate's outcome."""

    need: str
    notes: str
    results: list[Checked]
    proposal: dict[str, str] | None = None  # a paid candidate when no free one was kept

    @property
    def kept(self) -> Checked | None:
        return next((r for r in self.results if r.state == "kept"), None)

    def as_dict(self) -> dict[str, Any]:
        return {
            "need": self.need,
            "notes": self.notes,
            "results": [r.as_dict() for r in self.results],
            "proposal": self.proposal,
        }


def find_task(need: str, root: Path) -> str:
    have = [f"- {e['name']}: {e.get('summary', '')}" for e in vendored(root)]
    return (
        "\n\n".join(
            [
                f"# The need\n\n{need}",
                "# Skills the director has already\n\n" + ("\n".join(have) or "none"),
                f"Answer with at most {MAX_TRIES + 2} candidates, the best first; none is fine.",
            ]
        )
        + "\n"
    )


def find(
    asker: Asker,
    need: str,
    *,
    root: Path | None = None,
    suite: lessons.Suite = lessons.pytest_suite,
) -> Found:
    """Look for a skill for `need`; vendor the first free one that passes, else propose."""
    root = root or lessons.default_root()
    try:
        lessons.ready(root, "skills")
    except lessons.LessonError as err:
        raise SkillError(str(err)) from None
    answer = asker.ask(FIND_JOB, find_task(need, root))
    done = Found(need, " ".join(str(answer.get("notes") or "").split()), [])
    paid: list[dict[str, Any]] = []
    for cand in answer.get("candidates") or []:
        if not cand.get("free"):
            paid.append(cand)
            continue
        if len(done.results) >= MAX_TRIES:
            break
        try:
            made = add(
                asker,
                str(cand.get("repo")),
                str(cand.get("path") or ""),
                need=need,
                root=root,
                suite=suite,
            )
        except SkillError as err:
            made = Checked(
                str(cand.get("name") or "?"),
                str(cand.get("repo")),
                str(cand.get("path") or ""),
                "refused",
                problems=[str(err)],
            )
        done.results.append(made)
        if made.state == "kept":
            return done
    needs = [r for r in done.results if r.state == "needs"]
    if needs and needs[0].need:
        done.proposal = {"title": f"навичка {needs[0].name}", "text": needs[0].need.text()}
    elif paid:
        n = _need(paid[0].get("need"))
        n.what = n.what or f"{paid[0].get('name')} ({paid[0].get('repo')})"
        done.proposal = {"title": f"навичка {paid[0].get('name')}", "text": n.text()}
    return done


def report(made: Checked) -> str:
    """One skill's outcome for him, in Ukrainian."""
    where = made.source + (f" {made.path}" if made.path not in ("", ".") else "")
    if made.state == "kept":
        lines = [
            f"Навичку {made.name} встановлено: {made.summary}",
            f"Джерело: {where} @ {made.commit[:7]}, ліцензія {made.license}.",
            f"Прибрати: git revert {made.vendored[:7]}",
        ]
        if made.notes:
            lines.append("Примітки: " + "; ".join(made.notes))
        if made.warning:
            lines.append(made.warning)
    elif made.state == "needs":
        lines = [
            f"Навичка {made.name} ({where}) потребує ключа, акаунта чи оплати: "
            "не встановлено, пішла пропозиція."
        ]
    else:
        lines = [f"Навичку {made.name or '?'} ({where}) відхилено:", *made.problems[:5]]
    return "\n".join(lines) + "\n"


def find_report(done: Found) -> str:
    lines = [f"Пошук навички: {done.need}"]
    for made in done.results:
        lines += ["", report(made).rstrip()]
    if not done.results:
        lines.append("Вільних кандидатів не знайдено.")
    if done.proposal:
        lines += ["", "Платний варіант пішов пропозицією."]
    if done.notes:
        lines += ["", f"Нотатки: {done.notes}"]
    return "\n".join(lines) + "\n"
