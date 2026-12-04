from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _not_live(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never take the checkout they run in for the live clone, not even in the clone
    itself (the learning job runs the suite there): no pulls from a test."""
    home: Path = tmp_path_factory.mktemp("no-live-clone")
    monkeypatch.setenv("DIRECTOR_HOME", str(home))
