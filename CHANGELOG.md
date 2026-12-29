# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html), written
the way Python packaging spells it: `0.1.0a2` is semver's `0.1.0-alpha.2`.

## [0.1.0rc13] - 2026-12-29

- No changes since 0.1.0rc12.

## [0.1.0rc12] - 2026-12-29

- chore(deps-dev): bump myst-parser from 5.2.0 to 5.2.1 (#26)
- chore(deps-dev): bump types-pyyaml (#27)

## [0.1.0rc11] - 2026-12-22

- chore: improve design philosophy (#25)

## [0.1.0rc10] - 2026-12-22

- No changes since 0.1.0rc9.

## [0.1.0rc9] - 2026-12-22

- chore(deps): bump pyyaml from 6.0.4 to 6.0.5 (#22)

## [0.1.0rc8] - 2026-12-22

- chore(deps-dev): bump mypy from 2.4.1 to 2.5.0 (#21)
- chore(deps): bump typer from 0.29.3 to 0.29.5 (#20)

## [0.1.0rc7] - 2026-12-22

- chore(deps-dev): bump ruff from 0.17.7 to 0.17.8 (#23)
- chore(deps): bump docutils from 0.21.2 to 0.23.1 (#24)
- chore(deps-dev): bump types-pyyaml (#19)

## [0.1.0rc6] - 2026-12-16

- chore(deps-dev): bump types-pyyaml (#16)
- chore(deps-dev): bump ruff from 0.8.6 to 0.17.7 (#17)
- chore(deps-dev): bump sphinx from 8.2.3 to 9.2.0 (#18)

## [0.1.0rc5] - 2026-12-08

- chore(deps-dev): bump ruff from 0.8.6 to 0.17.6 (#12)

## [0.1.0rc4] - 2026-12-08

- chore(deps-dev): bump mypy from 1.20.2 to 2.4.1 (#13)

## [0.1.0rc3] - 2026-12-08

- chore(deps-dev): bump myst-parser from 4.0.1 to 5.2.0 (#14)

## [0.1.0rc2] - 2026-12-08

- chore(deps-dev): bump coverage from 7.17.5 to 7.18.0 (#15)

## [0.1.0rc1] - 2026-12-07

- No changes since 0.1.0b10.

## [0.1.0b10] - 2026-12-02

- No changes since 0.1.0b9.

## [0.1.0b9] - 2026-12-02

- No changes since 0.1.0b8.

## [0.1.0b8] - 2026-12-02

- No changes since 0.1.0b7.

## [0.1.0b7] - 2026-12-02

- chore(deps-dev): bump coverage from 7.17.2 to 7.17.5 (#8)
- chore(deps-dev): bump pytest from 9.0.3 to 9.2.0 (#9)
- chore(deps): bump typer from 0.20.1 to 0.29.3 (#7)
- chore(deps): bump astral-sh/setup-uv from 5 to 7 (#6)

## [0.1.0b6] - 2026-12-02

- chore(deps): bump actions/checkout from 4 to 7 (#5)
- chore(deps): bump pyyaml from 6.0.3 to 6.0.4 (#10)

## [0.1.0b5] - 2026-12-02

- chore(deps-dev): bump types-pyyaml (#11)

## [0.1.0b4] - 2026-12-02

- feat: init dep bot

## [0.1.0b3] - 2026-12-02

- Add Dependabot configuration for updates

## [0.1.0b2] - 2026-11-30

- chore(deps-dev): bump pytest from 8.4.2 to 9.0.3 (#4)

## [0.1.0b1] - 2026-11-30

- No changes since 0.1.0a7.

## [0.1.0a7] - 2026-11-19

- docs(readme): add examples

## [0.1.0a6] - 2026-11-15

### Changed

- Internal modules were regrouped into two subpackages: `pyspokes.discovery` and
  `pyspokes.definitions` moved to `pyspokes.loading`, and `pyspokes.resolutions` and
  `pyspokes.resolution_log` became `pyspokes.resolution.tracker` and `pyspokes.resolution.log`.
  Everything imported from `pyspokes` itself is unchanged; only code importing those modules
  directly needs updating.

## [0.1.0a5] - 2026-11-15

- docs: add tuto new section (#2)

## [0.1.0a4] - 2026-11-15

### Changed

- The command line is now installed as `pyspokes-cli` instead of `pyspokes`
  (`pyspokes-cli inventory`, `pyspokes-cli check`, `pyspokes-cli status`). The `cli` extra keeps
  its name: `pip install "pyspokes[cli]"`.

## [0.1.0a3] - 2026-11-15

- chore: improve pyroject.toml

## [0.1.0a2] - 2026-11-15

First public alpha of `pyspokes`.

### Added

- **Resolution by type.** `get_spoke(SomeInterface)` returns the highest-priority implementation
  and `get_spokes(SomeInterface)` returns all of them, optionally filtered by `name`. Spokes
  are returned as instances, or as the class or factory itself with `raw=True`.
- **Declarative spokes.** A package lists what it provides in a `spokes.yaml` YAML file at its
  root; each entry has a `path` and optional `name`, `priority` and `raw` fields.
  Malformed entries are skipped with a warning that names the problem, unknown fields included.
- **Programmatic registration** with `register_spoke`, and `disable_discovery` to skip the scan of
  installed packages entirely.
- **Discovery** of `spokes.yaml` files in regular installs, editable installs, uv workspaces and
  distributions whose import name differs from their distribution name. A package can also
  declare its definitions through a `pyspokes` entry point.
- **`Hub`**, the class behind the module-level functions, exported together with the
  shared `hub` instance, `SpokeDef` and `SpokeBinding`.
- **Typed errors** in `pyspokes.exceptions`, all deriving from `PySpokesError`:
  `SpokeDefinitionError`, `SpokeLoadError`, `SpokeNotFoundError` (a required spoke is
  missing) and `SpokeRawMismatchError` (`raw=False` requested for a raw spoke).
- **Configuration through the environment**, read when the hub is first used:
  `PYSPOKES_ONLY_PACKAGES`, `PYSPOKES_ONLY_SPOKES` and
  `PYSPOKES_TRACK_RESOLUTIONS`.
- **Traceability.** INFO logs describe every resolution and its call site, and
  `get_resolutions` returns what was resolved when tracking is enabled.
- **Command line**, installed with the `cli` extra (`pip install "pyspokes[cli]"`); the core
  library only depends on PyYAML.
    - `pyspokes inventory` prints a JSON report of every package and spoke found, with the reason
      for anything that was not loaded.
    - `pyspokes check` scans a codebase for `get_spoke()` / `get_spokes()` calls and
      reports what each one would resolve to, as JSON or as a table (`--format table`).
    - `pyspokes status` is a shortcut for `check --format table`.
- **Type information.** The package ships a `py.typed` marker: `get_spoke(Greeter)` is inferred
  as `Greeter | None`.

### Fixed

- Discovery no longer warns `Cannot locate the package: ... does not exist` for distributions whose
  metadata directory is not spelled in normalized form (for example `ruamel.yaml-0.17.40.dist-info`
  or an `.egg-info` directory): the directory the distribution was loaded from is used as is.

[0.1.0rc13]: https://github.com/ai-helpers/pyspokes/compare/0.1.0rc12...0.1.0rc13

[0.1.0rc12]: https://github.com/ai-helpers/pyspokes/compare/0.1.0rc11...0.1.0rc12

[0.1.0rc11]: https://github.com/ai-helpers/pyspokes/compare/0.1.0rc10...0.1.0rc11

[0.1.0rc10]: https://github.com/ai-helpers/pyspokes/compare/0.1.0rc9...0.1.0rc10

[0.1.0rc9]: https://github.com/ai-helpers/pyspokes/compare/0.1.0rc8...0.1.0rc9

[0.1.0rc8]: https://github.com/ai-helpers/pyspokes/compare/0.1.0rc7...0.1.0rc8

[0.1.0rc7]: https://github.com/ai-helpers/pyspokes/compare/0.1.0rc6...0.1.0rc7

[0.1.0rc6]: https://github.com/ai-helpers/pyspokes/compare/0.1.0rc5...0.1.0rc6

[0.1.0rc5]: https://github.com/ai-helpers/pyspokes/compare/0.1.0rc4...0.1.0rc5

[0.1.0rc4]: https://github.com/ai-helpers/pyspokes/compare/0.1.0rc3...0.1.0rc4

[0.1.0rc3]: https://github.com/ai-helpers/pyspokes/compare/0.1.0rc2...0.1.0rc3

[0.1.0rc2]: https://github.com/ai-helpers/pyspokes/compare/0.1.0rc1...0.1.0rc2

[0.1.0rc1]: https://github.com/ai-helpers/pyspokes/compare/0.1.0b10...0.1.0rc1

[0.1.0b10]: https://github.com/ai-helpers/pyspokes/compare/0.1.0b9...0.1.0b10

[0.1.0b9]: https://github.com/ai-helpers/pyspokes/compare/0.1.0b8...0.1.0b9

[0.1.0b8]: https://github.com/ai-helpers/pyspokes/compare/0.1.0b7...0.1.0b8

[0.1.0b7]: https://github.com/ai-helpers/pyspokes/compare/0.1.0b6...0.1.0b7

[0.1.0b6]: https://github.com/ai-helpers/pyspokes/compare/0.1.0b5...0.1.0b6

[0.1.0b5]: https://github.com/ai-helpers/pyspokes/compare/0.1.0b4...0.1.0b5

[0.1.0b4]: https://github.com/ai-helpers/pyspokes/compare/0.1.0b3...0.1.0b4

[0.1.0b3]: https://github.com/ai-helpers/pyspokes/compare/0.1.0b2...0.1.0b3

[0.1.0b2]: https://github.com/ai-helpers/pyspokes/compare/0.1.0b1...0.1.0b2

[0.1.0b1]: https://github.com/ai-helpers/pyspokes/compare/0.1.0a7...0.1.0b1

[0.1.0a7]: https://github.com/ai-helpers/pyspokes/compare/0.1.0a6...0.1.0a7

[0.1.0a6]: https://github.com/ai-helpers/pyspokes/compare/0.1.0a5...0.1.0a6

[0.1.0a5]: https://github.com/ai-helpers/pyspokes/compare/0.1.0a4...0.1.0a5

[0.1.0a4]: https://github.com/ai-helpers/pyspokes/compare/0.1.0a3...0.1.0a4

[0.1.0a3]: https://github.com/ai-helpers/pyspokes/compare/0.1.0a2...0.1.0a3

[0.1.0a2]: https://github.com/ai-helpers/pyspokes/tree/0.1.0a2
