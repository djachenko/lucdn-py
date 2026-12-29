from collections.abc import Callable
from pathlib import Path
from subprocess import CalledProcessError

import pytest
from justkitten.testing import CreateFiles

from lucdn.config import load
from lucdn.git import GitCheckout
from lucdn.sync import sync

Git = Callable[..., str]


class TestPublication:
    def test_only_json_changes(self, checkout: Path, remote: Path, git: Git, create_files: CreateFiles) -> None:
        (checkout / "old.json").unlink()

        create_files(
            checkout,
            {
                "new.json": "{}",
                "nested": {"item.json": "[]"},
                "other.txt": "private",
            },
        )

        sync("data")

        assert git(remote, "ls-tree", "-r", "--name-only", "main").splitlines() == ["nested/item.json", "new.json"]
        assert git(checkout, "status", "--porcelain") == "?? other.txt"

    def test_delete_last_file(self, checkout: Path, remote: Path, git: Git) -> None:
        (checkout / "old.json").unlink()

        sync("data")
        sync("data")

        assert git(remote, "ls-tree", "--name-only", "main") == ""

    def test_no_changes(self, checkout: Path, remote: Path, git: Git) -> None:
        before = git(remote, "rev-parse", "main")

        sync("data")

        assert git(remote, "rev-parse", "main") == before

    def test_retry_failed_push(self, checkout: Path, remote: Path, git: Git) -> None:
        (checkout / "new.json").write_text("{}")

        hook = remote / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)

        with pytest.raises(CalledProcessError):
            sync("data")

        pending = git(checkout, "rev-parse", "HEAD")

        assert load("data")["pending"] == pending
        assert git(checkout, "status", "--porcelain") == ""

        hook.unlink()
        sync("data")

        assert git(remote, "rev-parse", "main") == pending
        assert git(remote, "show", "main:new.json") == "{}"
        assert "pending" not in load("data")


class TestCheckoutSafety:
    def test_staged_changes(self, checkout: Path, git: Git) -> None:
        (checkout / "other.txt").write_text("private")
        git(checkout, "add", "other.txt")

        with pytest.raises(ValueError, match="Index"):
            sync("data")

        assert git(checkout, "diff", "--cached", "--name-only") == "other.txt"

    def test_changed_push_url(self, checkout: Path, git: Git) -> None:
        git(checkout, "config", "remote.origin.pushurl", str(checkout.parent / "other.git"))

        with pytest.raises(ValueError, match="URL"):
            sync("data")

    def test_foreign_commit(self, checkout: Path, git: Git) -> None:
        git(checkout, "commit", "--allow-empty", "-m", "foreign")

        with pytest.raises(ValueError, match="not created by LuCDN"):
            sync("data")

    def test_wrong_branch(self, checkout: Path, git: Git) -> None:
        git(checkout, "switch", "-c", "other")

        with pytest.raises(ValueError, match=r"(?i)branch"):
            sync("data")

    @pytest.mark.parametrize("directory", ["rebase-merge", "rebase-apply"])
    def test_preserves_existing_rebase(self, checkout: Path, directory: str) -> None:
        state = checkout / ".git" / directory
        state.mkdir()

        with pytest.raises(ValueError, match="rebase"):
            sync("data")

        assert state.is_dir()

    def test_concurrent_sync(self, checkout: Path) -> None:
        with GitCheckout(checkout).lock(), pytest.raises(ValueError, match="Another LuCDN sync"):
            sync("data")


class TestTwoMachines:
    def test_independent_changes(self, checkout: Path, other: Path) -> None:
        (checkout / "first.json").write_text("1")
        (other / "second.json").write_text("2")

        sync("data")
        sync("other")
        sync("data")

        assert (checkout / "second.json").read_text() == "2"
        assert (other / "first.json").read_text() == "1"

    def test_conflict_and_manual_resolution(self, checkout: Path, other: Path, git: Git) -> None:
        (checkout / "old.json").write_text("1")
        (other / "old.json").write_text("2")

        sync("data")

        with pytest.raises(ValueError, match="resolve the conflict"):
            sync("other")

        assert (other / "old.json").read_text() == "2"
        assert not (other / ".git" / "rebase-merge").exists()
        assert git(other, "status", "--porcelain") == ""

        git(other, "merge", "-s", "ours", "--no-edit", "origin/main")
        git(other, "push", "origin", "main")

        sync("other")

        assert "pending" not in load("other")
