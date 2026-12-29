"""Watch a checkout and retry publication after errors."""

import os
import select
import shutil
import signal
import subprocess
import sys
import time
from types import FrameType
from typing import IO

from lucdn.config import load
from lucdn.git import GitCheckout
from lucdn.service import notify_error
from lucdn.sync import sync


def changed_paths(buffer: bytes, chunk: bytes, root: bytes) -> tuple[bool, bytes]:
    """Consume complete NUL-terminated paths and retain an unfinished record."""
    records = (buffer + chunk).split(b"\0")
    remaining = records.pop()
    git_dir = root + b"/.git"
    changed = any(path and path != git_dir and not path.startswith(git_dir + b"/") for path in records)

    return changed, remaining


def _attempt_sync(name: str, retry: float, last_error: str | None) -> tuple[float, str | None]:
    try:
        sync(name)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        message = str(error)
        print(f"Sync failed, retrying in {retry:g}s: {message}", file=sys.stderr, flush=True)

        if message != last_error:
            notify_error(name, message)

        return time.monotonic() + retry, message

    return time.monotonic() + 600, None


def _watch_events(stream: IO[bytes], root: bytes, name: str, quiet: float, retry: float) -> None:
    deadline = time.monotonic()
    last_error = None
    buffer = b""

    while True:
        timeout = max(0, deadline - time.monotonic())
        ready, _, _ = select.select([stream], [], [], timeout)

        if not ready:
            deadline, last_error = _attempt_sync(name, retry, last_error)
            continue

        chunk = os.read(stream.fileno(), 65536)

        if not chunk:
            raise ValueError("fswatch exited")

        changed, buffer = changed_paths(buffer, chunk, root)

        if changed:
            deadline = time.monotonic() + quiet


def watch(name: str, quiet: float, retry: float) -> None:
    data = load(name)
    GitCheckout(data["path"]).validate(data)
    fswatch = shutil.which("fswatch")

    if not fswatch:
        raise ValueError("fswatch is required for watch")

    def stop(signum: int, frame: FrameType | None) -> None:
        raise KeyboardInterrupt

    previous = signal.signal(signal.SIGTERM, stop)

    try:
        process = subprocess.Popen([fswatch, "-0", "-r", data["path"]], stdout=subprocess.PIPE)
        try:
            assert process.stdout is not None
            _watch_events(process.stdout, os.fsencode(data["path"]), name, quiet, retry)
        finally:
            process.terminate()
            process.wait()
    finally:
        signal.signal(signal.SIGTERM, previous)
