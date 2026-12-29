"""Manage local Git data checkouts and publish their JSON changes."""

import subprocess
from pathlib import Path
from typing import Annotated

import typer

from lucdn.config import config_path, load
from lucdn.connection import connect, connection_name
from lucdn.service import notify_error, remove_service
from lucdn.watch import watch

app = typer.Typer(add_completion=False, no_args_is_help=True)


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    path: Annotated[str | None, typer.Option("--path")] = None,
    remote: Annotated[str | None, typer.Option("--remote")] = None,
) -> None:
    """Connect a data repository and publish JSON automatically."""
    if ctx.invoked_subcommand:
        return

    if not path or not remote:
        raise typer.BadParameter("Both --path and --remote are required")

    try:
        connect(path, remote)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        typer.echo(f"LuCDN: {error}", err=True)
        raise typer.Exit(1) from error


@app.command()
def disconnect(path: Annotated[str, typer.Option("--path")]) -> None:
    """Stop automatic publishing for a connected directory."""
    try:
        name = connection_name(path)
        load(name)
        remove_service(name)
        config_path(name).unlink()

        typer.echo(f"Disconnected {Path(path).expanduser().resolve()}")
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        typer.echo(f"LuCDN: {error}", err=True)
        raise typer.Exit(1) from error


@app.command(hidden=True)
def watch_service(name: str, quiet: float = 3, retry: float = 60) -> None:
    try:
        watch(name, quiet, retry)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        notify_error(name, str(error))
        typer.echo(f"LuCDN: {error}", err=True)
        raise typer.Exit(1) from error


if __name__ == "__main__":
    app()
