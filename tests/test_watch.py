import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from lucdn.watch import changed_paths


def test_partial_git_event_does_not_schedule_sync() -> None:
    changed, tail = changed_paths(b"", b"/data/.git\0/data/.gi", b"/data")

    assert not changed
    assert tail == b"/data/.gi"
    assert changed_paths(tail, b"t/index\0", b"/data") == (False, b"")


def test_partial_file_event_is_delivered_once_complete() -> None:
    changed, tail = changed_paths(b"", b"/data/.git/HEAD\0/data/one", b"/data")

    assert not changed
    assert changed_paths(tail, b".json\0/data/two", b"/data") == (True, b"/data/two")


@pytest.fixture
def poll_monitor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    binary = shutil.which("fswatch")

    if not binary:
        pytest.skip("fswatch is not installed")

    shim = tmp_path / "fswatch"
    shim.write_text(f'#!/bin/sh\nexec "{binary}" -m poll_monitor -l 1 "$@"\n')
    shim.chmod(0o755)

    notification = tmp_path / "osascript"
    notification.write_text("#!/bin/sh\nexit 0\n")
    notification.chmod(0o755)

    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])


def test_publish_change(checkout: Path, remote: Path, poll_monitor: None) -> None:
    args = [
        sys.executable,
        "-m",
        "lucdn.cli",
        "watch-service",
        "data",
        "--quiet",
        "0.3",
        "--retry",
        "1",
    ]

    with subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True) as process:
        try:
            time.sleep(2)

            (checkout / "watched.json").write_text('{"watched": true}')

            deadline = time.monotonic() + 12

            while time.monotonic() < deadline and process.poll() is None:
                result = subprocess.run(
                    ["git", "-C", str(remote), "show", "main:watched.json"],
                    capture_output=True,
                    text=True,
                )

                if result.returncode == 0:
                    assert result.stdout == '{"watched": true}'
                    return

                time.sleep(0.2)
        finally:
            process.terminate()

            try:
                _, errors = process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                raise

    pytest.fail(f"fswatch did not publish the change: {errors}")
