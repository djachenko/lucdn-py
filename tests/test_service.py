import plistlib
from pathlib import Path
from unittest.mock import Mock

import pytest

import lucdn.service as service


@pytest.fixture
def launchctl(monkeypatch: pytest.MonkeyPatch) -> Mock:
    command = Mock()

    monkeypatch.setattr("sys.platform", "darwin")
    monkeypatch.setattr("shutil.which", lambda _: "/somewhere/lucdn")
    monkeypatch.setattr("subprocess.run", command)

    return command


def test_install_and_remove(checkout: Path, tmp_path: Path, launchctl: Mock) -> None:
    target = tmp_path / "Library" / "LaunchAgents" / "org.lucdn.data.plist"

    service.install_service("data", 3, 60)

    plist = plistlib.loads(target.read_bytes())

    assert plist["ProgramArguments"] == [
        "/somewhere/lucdn",
        "watch-service",
        "data",
        "--quiet",
        "3",
        "--retry",
        "60",
    ]
    assert plist["RunAtLoad"]
    assert plist["KeepAlive"]
    assert launchctl.call_args.args[0][:2] == ["launchctl", "bootstrap"]

    service.remove_service("data")

    assert launchctl.call_args.args[0][:2] == ["launchctl", "bootout"]
    assert not target.exists()


def test_notification_passes_error_as_argument(monkeypatch: pytest.MonkeyPatch) -> None:
    run = Mock()
    message = 'error "text"'

    monkeypatch.setattr("sys.platform", "darwin")
    monkeypatch.setattr("subprocess.run", run)

    service.notify_error("data", message)

    args = run.call_args.args[0]

    assert args[-1] == message
    assert message not in args[2]
