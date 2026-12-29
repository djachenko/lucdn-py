# LuCDN Python

LuCDN publishes prepared JSON files from a local Git checkout. Files served through GitHub Pages are public: review files before publication and never include secrets or private data.

## Installation

The publisher requires Python, Git and [pipx](https://pipx.pypa.io/stable/installation/). The GitHub installation URL is provisional until the repository and a release are published:

```sh
curl -fsSL https://raw.githubusercontent.com/djachenko/lucdn-py/master/install.sh | bash
```

To install from a local checkout:

```sh
./install.sh --local
```

Both commands install or replace the `lucdn` console application through pipx. Make sure the pipx binary directory is on your `PATH` (see `pipx ensurepath`). To remove it, run `pipx uninstall lucdn`.

## Publisher

Connect a local directory to a data repository and start automatic synchronization:

```sh
lucdn --path ~/data/cullen --remote https://github.com/owner/data.git
```

The directory can be an existing Git checkout with the same `origin`, or an empty directory to clone into. LuCDN uses its current branch, installs a macOS login agent and starts watching immediately. It needs Git credentials and an author configured, plus `fswatch` on the PATH. Repositories can be connected on multiple machines. Changes to JSON files, including deletions, are committed and pushed; incoming changes are fetched periodically and combined using Git rebase. Other files are not automatically committed. Existing staged changes stop synchronization.

If changes conflict, LuCDN aborts the rebase, keeps the local commits, and reports the error in a macOS notification. Resolve the divergence and push the resolution using Git; LuCDN then resumes automatically. It will not push unrelated local commits. Git merges text rather than understanding JSON, so review concurrent changes to the same file. Service logs are stored in the XDG state directory (by default `~/.local/state/lucdn`).

To stop automatic publishing and remove the local connection:

```sh
lucdn disconnect --path ~/data/cullen
```

## Development

Use Python 3.11 or newer and [uv](https://docs.astral.sh/uv/) for development:

```sh
uv sync --locked --extra test
uv run --locked --extra test pytest
uv run --locked --extra test ruff check
uv run --locked --extra test ruff format --check src tests
uv run --locked --extra test mypy src/ tests/
uv build
```

The lock file records development and release dependencies; refresh it with `uv lock` after changing dependencies. Installation for users remains pipx-based. Branch checks and release use local uv-based workflows, based on the RepoKit Python workflows at tag `0.14.1`. Pull requests run tests on Linux and macOS and smoke-test the installed wheel; macOS checks install `fswatch`. The integration matrix excludes Windows because the publisher uses Unix file locking. Unlike the standard RepoKit Python template, these workflows do not publish to PyPI or TestPyPI.

The release workflow uses RepoKit's GitHub App authentication and requires the repository secrets `APP_CLIENT_ID` and `APP_PRIVATE_KEY`. It creates versioned releases from `master` when semantic-release finds releasable commits and refreshes `uv.lock` with the release version. The installer uses the archive of the latest GitHub release tag, so it requires a published repository and release.
