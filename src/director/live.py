"""The live clone (ADR 005): `~/.local/share/director`, always on `main`, pulled before work.

Consumers run the director from that clone, so a lesson merged on `main` reaches them on
the next call. The clone is never a place for task branches: off `main` it refuses to run
`direct` and refuses every write of its own (lessons, T09). A dev checkout is left alone.
"""

from __future__ import annotations

import fcntl
import os
import subprocess
from pathlib import Path

from director import resources

MAIN = "main"
GIT_TIMEOUT = 60  # seconds; a hung network git must not hold a consumer's run


class LiveError(Exception):
    """The live clone is off `main`, is not a clone of its own, or git failed."""


def home() -> Path:
    """Where the live clone lives: `DIRECTOR_HOME`, default `~/.local/share/director`."""
    value = os.environ.get("DIRECTOR_HOME")
    return Path(value).expanduser() if value else Path.home() / ".local/share/director"


def is_live(root: Path | None = None) -> bool:
    """True when this code runs from the live clone (not from a dev checkout)."""
    root = root or resources.repo_dir()
    return root.resolve() == home().resolve()


def git(root: Path, *args: str) -> str:
    """Run git in `root`; any failure is a `LiveError` naming the git command."""
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            timeout=GIT_TIMEOUT,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        raise LiveError(f"git {args[0]} gave no answer in {GIT_TIMEOUT} s") from None
    except FileNotFoundError:
        raise LiveError("git is not installed") from None
    if result.returncode != 0:
        raise LiveError(f"git {args[0]} failed: {(result.stderr or result.stdout).strip()}")
    return result.stdout.strip()


def branch(root: Path) -> str:
    """The branch the clone is on; refuse a folder that is not the top of its own clone.

    Without the top check, git walks up from a folder inside another repo and would pull
    that repo instead (the brain's T19).
    """
    top = git(root, "rev-parse", "--show-toplevel")
    if Path(top).resolve() != root.resolve():
        raise LiveError(f"{root} is not a clone of its own (git top is {top})")
    return git(root, "rev-parse", "--abbrev-ref", "HEAD")


def on_main(root: Path) -> None:
    """Refuse when the clone is not on `main`: its knowledge would not be the live one."""
    name = branch(root)
    if name != MAIN:
        raise LiveError(
            f"the live clone {root} is on {name!r}, not {MAIN!r}; "
            f"run `git -C {root} switch {MAIN}` (work on branches in a dev checkout)"
        )


def writable(root: Path | None = None) -> None:
    """Call before the director writes into its own clone: only on `main`."""
    root = root or resources.repo_dir()
    if is_live(root):
        on_main(root)


def before_direct(root: Path | None = None) -> str | None:
    """When run from the live clone: refuse off `main`, then pull.

    Returns a warning when the pull failed (offline): the run goes on with the knowledge
    already there. Raises `LiveError` only for the off-`main` refusal. In a dev checkout
    nothing happens.
    """
    root = root or resources.repo_dir()
    if not is_live(root):
        return None
    on_main(root)
    try:
        pull(root)
    except LiveError as err:
        return f"could not pull the live clone, using it as it is: {err}"
    return None


def pull(root: Path) -> None:
    """`git pull --rebase`, one at a time: consumers may call `direct` in parallel (two
    styles at once) while a lesson is applied, and a second git fails on the first's fetch."""
    with open(_lock_path(root), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        git(root, "pull", "--rebase", "--quiet")


def _lock_path(root: Path) -> Path:
    """A lock file inside the clone's git folder, out of the work tree."""
    return Path(git(root, "rev-parse", "--absolute-git-dir").strip()) / "director-pull.lock"
