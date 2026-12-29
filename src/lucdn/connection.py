"""Connect a checkout to automatic publication."""

import hashlib
import os
import shutil
import sys
from pathlib import Path

from lucdn.config import Connection, config_path, save
from lucdn.git import GitCheckout, clone, remote_value
from lucdn.service import install_service


def connection_name(path: str | Path) -> str:
    return hashlib.sha256(os.fsencode(str(Path(path).expanduser().resolve()))).hexdigest()[:24]


def connect(path: str | Path, remote: str) -> None:
    path = Path(path).expanduser().resolve()
    remote = remote_value(remote)
    name = connection_name(path)

    if config_path(name).exists():
        raise ValueError("This directory is already connected")

    if not shutil.which("fswatch"):
        raise ValueError("fswatch is required; install it before connecting")

    if sys.platform != "darwin":
        raise ValueError("Automatic background service is available only on macOS")

    if not path.exists() or (path.is_dir() and not any(path.iterdir())):
        path.parent.mkdir(parents=True, exist_ok=True)
        clone(remote, path)

    checkout = GitCheckout(path)
    branch = checkout.branch()
    data: Connection = {"path": str(path), "remote": remote, "branch": branch}

    checkout.validate(data)
    save(name, data)

    try:
        install_service(name, 3, 60)
    except Exception:
        config_path(name).unlink(missing_ok=True)
        raise

    print(f"Connected {path}")
