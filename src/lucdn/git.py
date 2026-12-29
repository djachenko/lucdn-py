"""Git process boundary and checkout operations."""

import fcntl
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from lucdn.config import Connection

JSON_PATHSPEC = ":(glob)**/*.json"


def run_git(*args: str, capture: bool = True, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(("git", *args), check=check, text=True, stdout=subprocess.PIPE if capture else None)


def remote_value(remote: str) -> str:
    path = Path(remote).expanduser()
    return str(path.resolve()) if path.exists() else remote


def clone(remote: str, path: Path) -> None:
    run_git("clone", "--", remote, str(path), capture=False)


class GitCheckout:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def _run(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        return run_git("-C", str(self.path), *args, check=check)

    def _output(self, *args: str, check: bool = True) -> str:
        return self._run(*args, check=check).stdout.strip()

    def git_dir(self) -> Path:
        return Path(self._output("rev-parse", "--absolute-git-dir"))

    def branch(self) -> str:
        return self._output("symbolic-ref", "--short", "HEAD")

    def head(self) -> str:
        return self._output("rev-parse", "HEAD")

    def _rebase_in_progress(self) -> bool:
        git_dir = self.git_dir()
        return (git_dir / "rebase-merge").exists() or (git_dir / "rebase-apply").exists()

    def validate(self, data: Connection) -> None:
        if self._rebase_in_progress():
            raise ValueError("A Git rebase is already in progress; finish it manually")

        if self._output("rev-parse", "--show-toplevel") != str(self.path):
            raise ValueError("Configured path is not the Git checkout root")

        if self.branch() != data["branch"]:
            raise ValueError("Checkout is not on the configured branch")

        urls = self._output("remote", "get-url", "--all", "origin").splitlines()
        pushes = self._output("remote", "get-url", "--push", "--all", "origin").splitlines()
        if urls != [data["remote"]] or pushes != [data["remote"]]:
            raise ValueError("Origin fetch or push URL differs from the configured remote")

        if self._run("diff", "--cached", "--quiet", check=False).returncode != 0:
            raise ValueError("Index is not clean; preserve and resolve staged changes first")

    @contextmanager
    def lock(self) -> Iterator[None]:
        with (self.git_dir() / "lucdn.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise ValueError("Another LuCDN sync is running for this checkout") from None

            try:
                yield
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)

    def fetch(self, branch: str) -> str:
        self._output("fetch", "--no-tags", "origin", f"refs/heads/{branch}")
        return self._output("rev-parse", "FETCH_HEAD")

    def is_ancestor(self, older: str, newer: str) -> bool:
        result = self._run("merge-base", "--is-ancestor", older, newer, check=False).returncode

        if result == 0:
            return True

        if result == 1:
            return False

        raise ValueError("Cannot compare local and remote history")

    def commit_json(self, expected_head: str) -> str | None:
        listing = self._output("ls-files", "--cached", "--others", "--exclude-standard", "--", JSON_PATHSPEC)

        if listing:
            self._output("add", "-A", "--", JSON_PATHSPEC)

        staged = self._run("diff", "--cached", "--quiet", check=False).returncode

        if staged == 0:
            return None

        if staged != 1:
            raise ValueError("Cannot inspect staged changes")

        staged_paths = self._output("diff", "--cached", "--name-only", "-z").split("\0")

        if any(path and not path.endswith(".json") for path in staged_paths):
            raise ValueError("Index changed during synchronization; inspect staged changes")

        if self.head() != expected_head:
            raise ValueError("HEAD changed during synchronization; inspect the checkout manually")

        self._output("commit", "--only", "-m", "Publish JSON data", "--", JSON_PATHSPEC)
        head = self.head()

        if self._output("rev-parse", f"{head}^") != expected_head:
            raise ValueError("HEAD changed during commit; inspect the checkout manually")

        return head

    def rebase(self, remote_head: str) -> str:
        if self._rebase_in_progress():
            raise ValueError("A Git rebase is already in progress; finish it manually")

        original_head = self.head()
        try:
            self._output("rebase", remote_head)
        except subprocess.CalledProcessError:
            git_dir = self.git_dir()
            for rebase_dir in (git_dir / "rebase-merge", git_dir / "rebase-apply"):
                try:
                    own_rebase = (rebase_dir / "orig-head").read_text().strip() == original_head and (
                        rebase_dir / "onto"
                    ).read_text().strip() == remote_head
                except OSError:
                    own_rebase = False

                if own_rebase:
                    self._output("rebase", "--abort", check=False)
                    break
            raise ValueError("Could not combine local and remote changes; resolve the conflict manually") from None

        return self.head()

    def push(self, head: str, branch: str) -> None:
        self._output("push", "origin", f"{head}:refs/heads/{branch}")
