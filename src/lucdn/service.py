"""macOS launchd service and notifications."""

import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

from lucdn.config import config_path, load


def notify_error(name: str, message: str) -> None:

    if sys.platform != "darwin":
        return

    script = "on run argv\n display notification (item 2 of argv) with title (item 1 of argv)\nend run"
    try:
        subprocess.run(
            ["osascript", "-e", script, "LuCDN: " + name, message],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        pass


def install_service(name: str, quiet: float, retry: float) -> None:
    load(name)

    if sys.platform != "darwin":
        raise ValueError("launchd is available only on macOS")

    executable = shutil.which("lucdn")

    if not executable:
        raise ValueError("lucdn executable is not on PATH")

    label = "org.lucdn." + name
    directory = Path.home() / "Library" / "LaunchAgents"
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / (label + ".plist")

    if target.exists():
        raise ValueError(f"Service already exists: {target}")

    state = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "lucdn"
    state.mkdir(parents=True, exist_ok=True)
    environment = {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}
    if "XDG_CONFIG_HOME" in os.environ:
        environment["XDG_CONFIG_HOME"] = os.environ["XDG_CONFIG_HOME"]

    plist = {
        "Label": label,
        "ProgramArguments": [executable, "watch-service", name, "--quiet", str(quiet), "--retry", str(retry)],
        "RunAtLoad": True,
        "KeepAlive": True,
        "EnvironmentVariables": environment,
        "StandardOutPath": str(state / (name + ".log")),
        "StandardErrorPath": str(state / (name + ".err.log")),
    }

    with target.open("xb") as output:
        plistlib.dump(plist, output)

    try:
        subprocess.run(["launchctl", "bootstrap", f"gui/{os.getuid()}", str(target)], check=True)
    except (OSError, subprocess.CalledProcessError):
        target.unlink()
        raise

    print(f"Installed and started {label}")


def remove_service(name: str) -> None:
    config_path(name)

    if sys.platform != "darwin":
        raise ValueError("launchd is available only on macOS")

    target = Path.home() / "Library" / "LaunchAgents" / ("org.lucdn." + name + ".plist")

    if not target.is_file():
        raise ValueError(f"Service does not exist: {target}")

    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}", str(target)], check=True)
    target.unlink()

    print(f"Stopped and removed org.lucdn.{name}")
