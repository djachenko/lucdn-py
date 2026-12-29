import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from lucdn.config import save

Git = Callable[..., str]


@pytest.fixture(autouse=True)
def isolated_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")

    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.com")


@pytest.fixture
def git() -> Git:
    def _git(path: Path, *args: str) -> str:
        return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()

    return _git


@pytest.fixture
def remote(tmp_path: Path, git: Git) -> Path:
    origin = tmp_path / "remote.git"
    seed = tmp_path / "seed"

    git(tmp_path, "init", "--bare", "-b", "main", str(origin))
    git(tmp_path, "init", "-b", "main", str(seed))

    (seed / "old.json").write_text("{}")

    git(seed, "add", "old.json")
    git(seed, "commit", "-m", "initial")
    git(seed, "push", str(origin), "main")

    return origin


@pytest.fixture
def clone(tmp_path: Path, remote: Path, git: Git) -> Callable[[str], Path]:
    def _clone(name: str) -> Path:
        path = tmp_path / name

        git(tmp_path, "clone", str(remote), str(path))

        save(
            name,
            {
                "path": str(path.resolve()),
                "remote": str(remote),
                "branch": "main",
            },
        )

        return path

    return _clone


@pytest.fixture
def checkout(clone: Callable[[str], Path]) -> Path:
    return clone("data")


@pytest.fixture
def other(clone: Callable[[str], Path]) -> Path:
    return clone("other")
