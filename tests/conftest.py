import shutil
import subprocess
from pathlib import Path

import pytest

from director import lessons

LESSONS = Path(__file__).parent / "fixtures" / "lessons"


@pytest.fixture(autouse=True)
def _not_live(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never take the checkout they run in for the live clone, not even in the clone
    itself (the learning job runs the suite there): no pulls from a test."""
    home: Path = tmp_path_factory.mktemp("no-live-clone")
    monkeypatch.setenv("DIRECTOR_HOME", str(home))
    state: Path = tmp_path_factory.mktemp("state")  # the work log (T22) never in his state
    monkeypatch.setenv("DIRECTOR_STATE", str(state))


def _git(cwd: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return done.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A copy of the knowledge and examples in a git checkout on `main`, pushed to a bare
    remote (`origin`)."""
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
    root = tmp_path / "work"
    root.mkdir()
    for name in lessons.ROOTS:
        shutil.copytree(LESSONS / name, root / name)
    _git(root, "init", "--quiet", "--initial-branch=main")
    _git(root, "add", ".")
    _git(root, "commit", "--quiet", "-m", "start")
    _git(root, "remote", "add", "origin", str(remote))
    _git(root, "push", "--quiet", "-u", "origin", "main")
    return root
