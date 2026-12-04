"""Where the director's data folders are: inside the installed package, else at the repo root."""

from pathlib import Path

_HERE = Path(__file__).resolve().parent


def repo_dir() -> Path:
    """The repo root of a source checkout (or the live clone)."""
    return _HERE.parents[1]


def data_dir(name: str) -> Path:
    """A data folder shipped with the package (`schema`, `knowledge`)."""
    for candidate in (_HERE / name, repo_dir() / name):
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError(f"{name} folder not found next to the director package")
