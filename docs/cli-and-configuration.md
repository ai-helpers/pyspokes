# CLI and configuration

## The `pyspokes-cli` command

The command is part of the `cli` extra:

```bash
pip install "pyspokes[cli]"
```

Without the extra, `pyspokes-cli` exits with a message telling you how to install
it. The library itself never imports the CLI.

| Command               | Does                                                             |
|-----------------------|------------------------------------------------------------------|
| `pyspokes-cli inventory`  | Prints every installed package and the spokes it provides, as JSON. |
| `pyspokes-cli check`      | Resolves every `get_spoke` / `get_spokes` call under a path.     |
| `pyspokes-cli status`     | `check --format table`.                                          |

### `pyspokes-cli inventory`

No arguments. The output format is described in
[Inspecting and debugging](inspecting.md#inventory-what-is-installed).

### `pyspokes-cli check [PATH]`

| Argument / option      | Default           | Meaning                                         |
|------------------------|-------------------|-------------------------------------------------|
| `PATH`                 | current directory | A Python file, or a directory scanned recursively. |
| `--format`, `-f`       | `json`            | `json` or `table`.                              |
| `--verbose`, `-v`      | off               | Add docstrings, function names and tracebacks.  |

Exits with status 1 if `PATH` does not exist. `check` executes the files it
scans; see the warning in
[Inspecting and debugging](inspecting.md#check-what-will-my-code-get).

### `pyspokes-cli status [PATH]`

Takes `PATH` and `--verbose` and prints the table form of `check`.

## Environment variables

The hub reads its configuration from the environment the first time it is
used, not when `pyspokes` is imported. Setting a variable from Python works as
long as it happens before the first `get_spoke`, `get_spokes` or
`register_spoke` call.

| Variable                      | Value                         | Effect                                   |
|-------------------------------|-------------------------------|------------------------------------------|
| `PYSPOKES_ONLY_PACKAGES`      | comma-separated package names | Ignore `spokes.yaml` files of every other package. |
| `PYSPOKES_ONLY_SPOKES`        | comma-separated spoke ids     | Register only these spokes.              |
| `PYSPOKES_TRACK_RESOLUTIONS`  | `1`, `true`, `yes` or `on`    | Turn on [resolution tracking](inspecting.md#resolution-tracking). |

All three are unset by default, which means no filtering and no tracking.

### `PYSPOKES_ONLY_PACKAGES`

Names are import package names, the ones that appear as keys in the inventory:

```bash
PYSPOKES_ONLY_PACKAGES=notify_app,billing_spokes python main.py
```

A package left out is reported in the inventory with the reason
`Not listed in PYSPOKES_ONLY_PACKAGES.` and logged at `WARNING`.

### `PYSPOKES_ONLY_SPOKES`

A spoke id is the package name followed by the `path` from `spokes.yaml`:

```bash
PYSPOKES_ONLY_SPOKES=notify_app.channels.EmailNotifier python main.py
```

With this set, `get_spokes(Notifier)` returns the e-mail channel alone. The
filter also applies to `register_spoke`.

Besides pinning an environment to known implementations, the variable shortens
discovery: once every listed spoke has been found, the hub stops reading
further `spokes.yaml` files.

### Using the filters in tests

```python
def test_only_email(monkeypatch):
    monkeypatch.setenv("PYSPOKES_ONLY_SPOKES", "notify_app.channels.EmailNotifier")
    hub = Hub()
    assert [type(n).__name__ for n in hub.get_spokes(Notifier)] == ["EmailNotifier"]
```

Create a fresh `Hub` in such tests. The shared `pyspokes.hub` reads the
environment once and keeps what it read.
