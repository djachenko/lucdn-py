"""Persistent connection settings."""

import json
import os
import re
from pathlib import Path
from typing import NotRequired, TypedDict


class Connection(TypedDict):
    path: str
    remote: str
    branch: str
    pending: NotRequired[str]


def config_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "lucdn"


def config_path(name: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
        raise ValueError("Name must contain only letters, digits, underscores and hyphens")

    return config_dir() / (name + ".json")


def save(name: str, data: Connection) -> None:
    path = config_path(name)
    path.parent.mkdir(parents=True, exist_ok=True)

    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    os.replace(temporary, path)


def load(name: str) -> Connection:
    value = json.loads(config_path(name).read_text())
    if not isinstance(value, dict):
        raise ValueError("Invalid connection configuration")

    if any(not isinstance(value.get(key), str) for key in ("path", "remote", "branch")):
        raise ValueError("Invalid connection configuration")

    if "pending" in value and not isinstance(value["pending"], str):
        raise ValueError("Invalid connection configuration")

    result: Connection = {"path": value["path"], "remote": value["remote"], "branch": value["branch"]}
    if "pending" in value:
        result["pending"] = value["pending"]

    return result
