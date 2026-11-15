# AGENTS.md

Guidance for AI code assistants working in this repository.

## What this project is

**pyspokes** is a plugin system: the application is the hub and each pluggable implementation is a spoke. Spoke packages declare their implementations in a `spokes.yaml` YAML file at the package
root; pyspokes scans installed distributions for these files and resolves implementations by
interface type via `get_spoke(SomeInterface)` / `get_spokes(SomeInterface)`. Higher `priority`
wins; `name` disambiguates. It also ships a Typer-based CLI (`pyspokes-cli`) for inspecting and
validating spokes.

## Repository layout

```
src/pyspokes/
├── __init__.py                   # Public API (get_spoke, get_spokes, register_spoke, types, errors)
├── exceptions.py                 # PySpokesError and its subclasses (all pyspokes errors live here)
├── hub.py                        # Core: Hub (scan, registration, resolution) and the module-level API
├── bindings.py                   # SpokeDef and runtime wrappers
├── config.py                     # Runtime config from PYSPOKES_* environment variables, read at call time
├── inventory.py                  # Builds spoke discovery reports
├── _constants.py                 # Shared constants (env var prefix, logger name "pyspokes")
├── py.typed                      # Marker telling type checkers the package is typed (keep it)
├── loading/                      # Finding and parsing spokes.yaml
│   ├── discovery.py              # Finds spokes.yaml files in installed distributions
│   └── definitions.py            # Loads and validates spokes.yaml contents
├── resolution/                   # What was resolved, and where
│   ├── tracker.py                # Tracks which spokes were resolved where
│   └── log.py                    # INFO-level injection reports (what was returned, and from which call site)
└── cli/                          # Command-line tools; needs the optional `cli` extra (typer, rich)
    ├── __init__.py               # `main` entry point; explains how to install the extra when it is missing
    ├── app.py                    # Typer app (commands: inventory, check, status)
    ├── inventory.py, check.py    # Command implementations
    ├── scanner.py                # Static AST scan for get_spoke/get_spokes call sites
    └── executor.py               # Runs scanned files to resolve them — it executes user code, be careful
tests/                            # pytest suite; a package (`from tests.support import ...`), helpers in support.py / conftest.py
docs/                             # Sphinx documentation (MyST markdown, furo theme)
tasks/*.mk                        # Make task definitions, included by the root Makefile
scripts/release.py                # Release helper for the workflows: next version + changelog stamping
scripts/run_perf.py               # Manual benchmark: spoke discovery, working tree vs a base git ref
```

## Toolchain and commands

The project uses **uv** for everything (dependencies, running tools, building). Python >= 3.13.
Day-to-day commands are make tasks (`make help` lists them):

```bash
uv sync --all-groups   # install all dependency groups (dev, test, docs)
make check-tests       # run the unit tests (uv run --group test pytest)
make check-coverage    # coverage run + report, fails under 80%
make check-format      # ruff format --check . (sources, tests, scripts)
make check-quality     # ruff check . (sources, tests, scripts)
make check-types       # mypy on src/ (config in pyproject.toml, check_untyped_defs on)
make check-lock        # verify uv.lock matches pyproject.toml
make checkers          # all of the above checks (what CI runs)
make formatters        # auto-format with ruff
make badges            # regenerate the committed SVG badges in docs/_static/badges/
make documenters       # build the Sphinx docs
```

Run a single test with `uv run --group test pytest tests/test_parsing.py -k <name>`.

## Conventions

- **Formatting/linting:** ruff, line length **150**. Enabled rule sets: pycodestyle, pyflakes,
  isort, bugbear, comprehensions, pep8-naming, pyupgrade, pydocstyle (pep257 convention). Public functions,
  classes and methods need docstrings (D100/D104 module/package docstrings are exempt).
- **Typing:** the package ships `py.typed`, so annotations are public API and must pass
  `make check-types`. Use modern syntax (`list[str]`, `str | None`), never `typing.List/Optional`.
- **Badges:** the README badges are committed files, not live. Run `make badges` after a change
  that moves coverage.
- **Tests:** plain pytest in `tests/`, named `test_*.py`. Coverage must stay >= 80%
  (`make check-coverage` is the gate CI runs).
- **Dependencies:** the only runtime dependency is pyyaml; typer and rich belong to the optional
  `cli` extra, and nothing outside `pyspokes/cli/` may import them. Add dev tooling to the
  appropriate `[dependency-groups]` entry in `pyproject.toml`, then run `uv lock` — CI fails if
  `uv.lock` is stale.
- **Changelog:** notable changes are recorded in `CHANGELOG.md`, under `## [Unreleased]` (see Versioning).
- **Commit style:** conventional commits (`feat:`, `fix:`, `chore:`, `feat!:` for breaking changes) — they drive the version bump.

## CI and release

GitHub Actions workflows in `.github/workflows/`:

- `ci.yml` — on push/PR to `main`: `uv sync --all-groups` then `make checkers`.
- `sphinxdocs.yml` — on push to `main`: builds docs and deploys to GitHub Pages (`gh-pages` branch).
- `release.yml` — on push to `main` (every merged PR), or manual dispatch on `main` with an
  explicit bump: computes the next version, dates the changelog, runs `make checkers`, commits
  `chore(release): <version>`, tags it and dispatches `publication.yml` on the tag.
- `publication.yml` — on a version tag: `uv build` + publish to PyPI (trusted publishing).
- `publication-dev.yml` — manual dispatch on a feature branch: publishes an alpha/beta/rc
  pre-release to PyPI and tags it, without modifying the branch.

## Versioning

Semantic Versioning in its PEP 440 spelling (`0.1.0a2`, `0.1.0rc1`, `0.2.0`); tags are the bare
version. Never edit the version in `pyproject.toml` by hand: the release workflows bump it from
the conventional-commit messages since the last tag (breaking -> major, or minor while in `0.x`;
`feat` -> minor; anything else -> patch; a pre-release -> its next number). The logic is in
`scripts/release.py` (standard library only, tested by `tests/test_release_script.py`). Notable
changes go under a `## [Unreleased]` section at the top of `CHANGELOG.md`; the release workflow
renames it to the released version.

## Performance benchmarking

`scripts/run_perf.py` benchmarks spoke-file discovery in the working tree against a base git
ref (`main` by default, `--base <ref>` to change it). It extracts that ref's whole `src/pyspokes`
with `git archive` and times each version in its own subprocess, then prints median/mean/min/max
timings plus a working-tree/base ratio. Run it manually with `uv run python scripts/run_perf.py` after
touching discovery code (`loading/discovery.py`, `hub.py`). It is a
script, not a test: it depends on git state and a populated environment, so keep it out of `tests/`.

## Gotchas

- Tests import the installed (editable) `pyspokes` package and their own helpers as `tests.support`,
  which works because `tests/` has an `__init__.py`. `scripts/run_perf.py` expects
  the package at `src/pyspokes` and imports `pyspokes.loading.discovery.find_spoke_files`.
- Runtime behavior is configured through `PYSPOKES_*` environment variables (see `config.py`),
  read at call time — tests rely on setting them before the hub is first used.
- `pyspokes.cli.executor` imports and executes the files it scans; treat any change there
  with care and never point it at untrusted code in examples or tests.
