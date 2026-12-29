from pathlib import Path
from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

import lucdn.cli as cli
import lucdn.connection as connection
from lucdn.config import config_dir, load


def test_connect_arguments(monkeypatch: pytest.MonkeyPatch) -> None:
    connect = Mock()
    monkeypatch.setattr(cli, "connect", connect)

    result = CliRunner().invoke(cli.app, ["--path", ".", "--remote", "https://example.com/data.git"])

    assert result.exit_code == 0, result.output
    connect.assert_called_once_with(".", "https://example.com/data.git")


@pytest.mark.parametrize("arguments", [["--path", "."], ["--remote", "repo"]])
def test_incomplete_arguments(arguments: list[str]) -> None:
    result = CliRunner().invoke(cli.app, arguments)

    assert result.exit_code == 2
    assert "Both --path and --remote" in result.output


@pytest.fixture
def install(monkeypatch: pytest.MonkeyPatch) -> Mock:
    service = Mock()

    monkeypatch.setattr("sys.platform", "darwin")
    monkeypatch.setattr("shutil.which", lambda _: "/bin/fswatch")
    monkeypatch.setattr(connection, "install_service", service)

    return service


def test_connect_clones_default_branch(tmp_path: Path, remote: Path, install: Mock) -> None:
    target = tmp_path / "new"

    target.mkdir()
    connection.connect(target, str(remote))

    name = connection.connection_name(target)
    install.assert_called_once_with(name, 3, 60)

    assert load(name) == {
        "path": str(target.resolve()),
        "branch": "main",
        "remote": str(remote),
    }


def test_install_failure_removes_configuration(tmp_path: Path, remote: Path, install: Mock) -> None:
    install.side_effect = ValueError("failed")

    with pytest.raises(ValueError, match="failed"):
        connection.connect(tmp_path / "new", str(remote))

    assert not list(config_dir().glob("*.json"))
