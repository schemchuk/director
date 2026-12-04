"""The live clone (T07, ADR 005): pulled before `direct`, refused off `main`."""

import subprocess
from pathlib import Path
from typing import Any

import pytest

from director import live, resources
from director.cli import main
from director.resources import data_dir

SCRIPT = data_dir("schema") / "samples" / "script.v1.json"


def _git(cwd: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return done.stdout.strip()


@pytest.fixture
def clone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """A bare remote, a live clone of it on `main` (DIRECTOR_HOME), and a second writer."""
    for key, value in {
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
        "GIT_CONFIG_GLOBAL": str(tmp_path / "gitconfig"),
    }.items():
        monkeypatch.setenv(key, value)
    remote = tmp_path / "remote.git"
    _git(tmp_path, "init", "--quiet", "--bare", "--initial-branch=main", str(remote))
    writer = tmp_path / "writer"
    _git(tmp_path, "clone", "--quiet", str(remote), str(writer))
    _git(writer, "switch", "--quiet", "-c", "main")
    (writer / "a.txt").write_text("one\n")
    _git(writer, "add", "a.txt")
    _git(writer, "commit", "--quiet", "-m", "one")
    _git(writer, "push", "--quiet", "-u", "origin", "main")
    home = tmp_path / "director"
    _git(tmp_path, "clone", "--quiet", str(remote), str(home))
    monkeypatch.setenv("DIRECTOR_HOME", str(home))
    return home, writer


def _push(writer: Path, text: str) -> None:
    (writer / "a.txt").write_text(text)
    _git(writer, "commit", "--quiet", "-am", text.strip())
    _git(writer, "push", "--quiet")


def test_home_defaults_to_local_share(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DIRECTOR_HOME", raising=False)
    assert live.home() == Path.home() / ".local/share/director"


def test_dev_checkout_is_left_alone() -> None:
    assert not live.is_live()
    assert live.before_direct() is None
    live.writable()


def test_live_clone_pulls_before_direct(clone: tuple[Path, Path]) -> None:
    home, writer = clone
    _push(writer, "two\n")
    assert live.is_live(home)
    assert live.before_direct(home) is None
    assert (home / "a.txt").read_text() == "two\n"


def test_live_clone_off_main_refuses(clone: tuple[Path, Path]) -> None:
    home, _ = clone
    _git(home, "switch", "--quiet", "-c", "feat/x")
    with pytest.raises(live.LiveError, match="on 'feat/x', not 'main'"):
        live.before_direct(home)
    with pytest.raises(live.LiveError, match="not 'main'"):
        live.writable(home)


def test_offline_pull_warns_and_goes_on(clone: tuple[Path, Path]) -> None:
    home, _ = clone
    _git(home, "remote", "set-url", "origin", str(home.parent / "gone.git"))
    warning = live.before_direct(home)
    assert warning is not None and "could not pull" in warning


def test_folder_inside_another_clone_is_refused(
    clone: tuple[Path, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    home, _ = clone
    inner = home / "inner"
    inner.mkdir()
    monkeypatch.setenv("DIRECTOR_HOME", str(inner))
    with pytest.raises(live.LiveError, match="not a clone of its own"):
        live.before_direct(inner)


class NoModel:
    def ask(self, job: Any, task: str) -> dict[str, Any]:
        raise AssertionError("the model must not be asked off main")


def test_cli_direct_refuses_off_main(
    clone: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    home, _ = clone
    _git(home, "switch", "--quiet", "-c", "feat/x")
    monkeypatch.setattr(resources, "repo_dir", lambda: home)
    code = main(["direct", str(SCRIPT), "--style", "lively-comedy"], asker=NoModel())
    assert code == 2
    assert "not 'main'" in capsys.readouterr().err


def test_where_in_live_clone(
    clone: tuple[Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    home, _ = clone
    monkeypatch.setattr(resources, "repo_dir", lambda: home)
    assert main(["where"]) == 0
    assert "live clone, on main" in capsys.readouterr().out
    _git(home, "switch", "--quiet", "-c", "feat/x")
    assert main(["where"]) == 1


def test_where_in_dev_checkout(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["where"]) == 0
    assert "dev checkout" in capsys.readouterr().out


def test_parallel_pulls_do_not_fail(clone: tuple[Path, Path]) -> None:
    """Two `direct` calls at once (two styles): one pull waits for the other."""
    from concurrent.futures import ThreadPoolExecutor

    home, writer = clone
    _push(writer, "three\n")
    with ThreadPoolExecutor(4) as pool:
        warnings = list(pool.map(lambda _: live.before_direct(home), range(4)))
    assert warnings == [None] * 4
    assert (home / "a.txt").read_text() == "three\n"
