# Contributing to pyspokes

Thanks for your interest in contributing! This document explains how to set up your environment,
make changes, and get them merged.

## Prerequisites

- Python 3.13+
- [uv](https://docs.astral.sh/uv/) (used for dependencies, running tools, and building)
- `make`

## Getting set up

```bash
git clone https://github.com/ai-helpers/pyspokes.git
cd pyspokes
uv sync --all-groups
```

This installs the runtime dependencies plus the `dev`, `test`, and `docs` groups.

## Development workflow

1. Create a feature branch from `main`.
2. Make your changes, including tests for any new behavior.
3. Run the checks (see below) until everything passes.
4. Update `CHANGELOG.md` if the change is notable (new feature, fix, breaking change): add your
   entry under a `## [Unreleased]` section at the top, creating it if needed.
5. Open a pull request against `main`.

## Running the checks

Day-to-day commands are exposed as make tasks (`make help` lists them all). CI runs
`make checkers`, so run it locally before pushing:

```bash
make checkers        # everything CI runs: lock, format, quality, types, coverage
```

Or individually:

```bash
make check-tests     # unit tests with pytest
make check-coverage  # coverage report — must stay >= 80%
make check-format    # ruff format --check on sources, tests and scripts
make check-quality   # ruff check on sources, tests and scripts
make check-types     # mypy on src/
make check-lock      # verify uv.lock matches pyproject.toml
make formatters      # auto-format the sources and tests with ruff
make badges          # regenerate the README badges (run it when coverage changes)
```

To run a single test file or test:

```bash
uv run --group test pytest tests/test_parsing.py
uv run --group test pytest tests/test_parsing.py -k <test_name>
```

## Coding conventions

- **Formatting and linting** are enforced with [ruff](https://docs.astral.sh/ruff/) (line length
  150). Run `make formatters` before committing.
- **Type hints** are checked with [mypy](https://mypy-lang.org/) (`make check-types`). The package
  ships a `py.typed` marker, so its annotations are part of the public API: keep them accurate and
  use modern syntax (`list[str]`, `str | None`).
- **Docstrings** are required on public functions, classes, and methods (pydocstyle, pep257
  convention).
- **Tests** live in `tests/`, are named `test_*.py`, and use plain pytest. Overall coverage must
  stay at or above 80% — `make check-coverage` is the gate CI enforces.
- **Dependencies:** keep runtime dependencies minimal. Development tooling goes in the appropriate
  `[dependency-groups]` entry of `pyproject.toml`. After changing dependencies, run `uv lock` and
  commit the updated `uv.lock` — CI fails if the lock file is stale.
- **Commit messages** use [conventional-commit](https://www.conventionalcommits.org/) prefixes:
  `feat:`, `fix:`, `chore:`, `docs:`... They decide the next version number (see
  [Versioning and releases](#versioning-and-releases)), so pick them with care — with squash
  merges, the pull request title is the commit message.

## Versioning and releases

pyspokes follows [Semantic Versioning](https://semver.org/), written the way Python packaging
(PEP 440) spells it: `MAJOR.MINOR.PATCH`, with an `aN` / `bN` / `rcN` suffix for pre-releases
(`0.1.0a2` is semver's `0.1.0-alpha.2`). Git tags are the bare version, without a `v` prefix.
You never edit the version by hand: the workflows below do it, using `scripts/release.py`.

**Every merge on `main` is a release.** The `Release` workflow looks at the commits merged since
the last tag, bumps the version, dates the pending changelog section, commits
`chore(release): <version>`, tags it and starts the `Release Publication` workflow, which
publishes the tag to PyPI.

| Commits since the last release                      | Bump                          |
| --------------------------------------------------- | ----------------------------- |
| a breaking change (`feat!:`, `fix!:`, or a `BREAKING CHANGE:` footer) | major (minor while the version is `0.x`) |
| a `feat:`                                           | minor                         |
| anything else (`fix:`, `chore:`, `docs:`...)        | patch                         |
| any, while the current version is a pre-release     | next pre-release (`0.1.0a2` -> `0.1.0a3`) |

To decide the bump yourself, run the `Release` workflow manually on `main` and pick it: `stable`
finalizes a pre-release (`0.1.0a3` -> `0.1.0`), `beta` / `rc` move a pre-release forward,
`alpha` / `beta` / `rc` from a stable version start a pre-release cycle on `main`, and `major`
is the only way to reach `1.0.0`.

**Pre-release from a feature branch.** Run the `Publication - Dev` workflow manually, choose your
branch in "Use workflow from" and the kind (`alpha`, `beta`, `rc`). It publishes the next
pre-release of the version your branch would release once merged (`0.2.0a1` for a `feat:` on top
of `0.1.3`), using the first number that is not tagged yet. The version bump only exists on the
tag: your branch is not modified.

## Performance-sensitive changes

If your change touches spoke discovery (`src/pyspokes/hub.py`,
`src/pyspokes/loading/discovery.py`), run the benchmark to compare your working tree against `main`:

```bash
uv run python scripts/run_perf.py
```

Include the printed ratio in your pull request description if the change is performance-motivated.

## Documentation

The documentation lives in `docs/` (MyST markdown, built with Sphinx and the furo theme) and is
deployed to GitHub Pages on every push to `main`. To build it locally:

```bash
make documenters
```

If you add or change user-facing behavior, update the relevant page in `docs/` as well.

## Reporting issues

When filing a bug report, include:

- The pyspokes version and Python version
- A minimal reproduction (ideally a small spoke package layout and the `spokes.yaml` involved)
- The relevant log output — enabling the `pyspokes` logger at `INFO` level prints discovery and
  injection reports that make most resolution issues easy to diagnose

## Code of conduct

Be respectful and constructive. We want contributing to pyspokes to be a pleasant experience for
everyone.
