# Inspecting and debugging

Resolution happens at runtime and depends on what is installed, so PySpokes
ships four ways to see what the hub is doing:

| Tool                              | Answers                                              |
|-----------------------------------|------------------------------------------------------|
| [`pyspokes-cli inventory`](#inventory-what-is-installed) | Which packages and spokes can the hub see, and why not the others? |
| [`pyspokes-cli check`](#check-what-will-my-code-get)     | What will each `get_spoke` call in my code return?  |
| [Logs](#logs-what-happened-at-runtime)               | What was resolved, and from which line?             |
| [Resolution tracking](#resolution-tracking)          | Which implementations did this process actually use? |

The two commands need the `cli` extra: `pip install "pyspokes[cli]"`.

## Inventory: what is installed

```bash
pyspokes-cli inventory
```

prints a JSON object with one key per installed package. A package that
provides spokes looks like this:

```json
"notify_app": {
  "path": "/work/.venv/lib/python3.13/site-packages/notify_app-0.1.0.dist-info",
  "resolved_path": "/work/notify-app/notify_app",
  "loaded": true,
  "spokes": {
    "channels.EmailNotifier": {
      "def": { "path": "channels.EmailNotifier", "name": "email" },
      "valid": true
    },
    "channels.SlackNotifier": {
      "def": { "path": "channels.SlackNotifier", "name": "slack", "priority": 5 },
      "valid": true
    }
  }
}
```

and one that does not:

```json
"rich": {
  "path": "/work/.venv/lib/python3.13/site-packages/rich",
  "loaded": false,
  "reason": "The package has no spokes.yaml file."
}
```

- `loaded` says whether a `spokes.yaml` was found and read for that package.
- `resolved_path` appears when the package lives somewhere other than `path`,
  as with an editable install.
- Each spoke has the `def` it was declared with and a `valid` flag. An invalid
  spoke carries a `reason`.

The inventory is plain JSON, so `jq` does the filtering:

```bash
# packages that provide spokes
pyspokes-cli inventory | jq 'to_entries | map(select(.value.loaded)) | map(.key)'

# every spoke that failed to load, with the reason
pyspokes-cli inventory | jq '[.[] | .spokes // {} | to_entries[] | select(.value.valid | not)
                          | {spoke: .key, reason: .value.reason}]'
```

Saving the inventory in two environments and diffing the files is a quick way
to explain why they behave differently.

## Check: what will my code get

```bash
pyspokes-cli check src/        # JSON
pyspokes-cli status src/       # the same, as a table
```

`check` finds every `get_spoke` and `get_spokes` call under a path, including
aliased imports (`from pyspokes import get_spoke as gs`, `import pyspokes as ps`),
and resolves each one against the current environment.

```text
$ pyspokes-cli status main.py -v
┏━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Spoke type ┃ Required ┃ Has default ┃ Name    ┃ Status  ┃ Docstring                            ┃
┡━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Notifier   │ False    │ False       │ N/A     │ success │ Deliver a short message to a person. │
│ Notifier   │ False    │ False       │ 'email' │ success │ Deliver a short message to a person. │
│ Notifier   │ False    │ False       │ N/A     │ success │ Deliver a short message to a person. │
└────────────┴──────────┴─────────────┴─────────┴─────────┴──────────────────────────────────────┘
```

The JSON form has one object per call:

```json
{
  "location": "main.py:7",
  "status": "success",
  "result": {
    "type": "class",
    "name": "EmailNotifier",
    "module": "notify_app.channels",
    "qualname": "EmailNotifier"
  },
  "error": null,
  "used_default": false,
  "args": { "positional": ["Notifier"], "keyword": { "name": "'email'" } }
}
```

- `status` is `error` when the call would raise, for example a `required`
  spoke that is missing; `error` then holds the exception type and message.
- `used_default` is true when nothing matched and the call has a `default`.
- `-v` adds the docstring of the requested type, the function called and the
  local name it was called under, plus a traceback for errors.

:::{warning}
To know which type a call asks for, `check` imports and executes the files it
scans. Module-level code runs, with its side effects. Only point it at code
you trust.
:::

`check` is a good fit for CI: run it after installing the production
dependencies and fail the build if any call has `"status": "error"`.

## Logs: what happened at runtime

PySpokes logs to the `pyspokes` logger (exported as `pyspokes.LOGGER_NAME`) and
is silent unless you raise its level:

```python
import logging

from pyspokes import LOGGER_NAME

logging.basicConfig(format="%(levelname)s %(message)s")
logging.getLogger(LOGGER_NAME).setLevel(logging.INFO)
```

At `INFO`, the first request logs what discovery found:

```text
INFO Registered spokes:
  <class 'notify_app.channels.EmailNotifier'> from SpokeDef(path='channels.EmailNotifier', name='email', priority=1, raw=False) in notify_app
  <class 'notify_app.channels.SlackNotifier'> from SpokeDef(path='channels.SlackNotifier', name='slack', priority=5, raw=False) in notify_app
  <class 'notify_app.notifier.Notifier'> from SpokeDef(path='channels.make_sms_notifier', name='sms', priority=1, raw=False) in notify_app
INFO Spoke scan completed in 0:00:00.019732
```

The type at the start of each line is what the spoke answers to. For the
factory on the third line it is `Notifier`, the return annotation.

Every `get_spoke` call then logs what it returned and where it was called
from:

```text
INFO Spoke resolution
INFO   requested: <class 'notify_app.notifier.Notifier'>
INFO   returned: <notify_app.channels.SlackNotifier object at 0x1039e52b0> (<class 'notify_app.channels.SlackNotifier'>)
INFO   source: SpokeDef(path='channels.SlackNotifier', name='slack', priority=5, raw=False) in notify_app
INFO   called from: /work/logs.py:9:11
INFO   call: ['notifier = get_spoke(Notifier)\n']
```

When no spoke matched, `source` reads `default value`. `get_spokes` logs a
resolution only in that fallback case.

Finding the call site means walking the stack, which is not free. It is only
done when `INFO` is enabled, so leave the logger at `WARNING` in production
unless you are investigating.

| Level     | What you get                                                      |
|-----------|-------------------------------------------------------------------|
| `WARNING` | Spokes and packages that were skipped, and why                    |
| `INFO`    | The list of registered spokes, and one block per resolution       |
| `DEBUG`   | Import timings and the candidates considered                      |

## Resolution tracking

Tracking records which implementation answered which request, so you can dump
the mapping at the end of a run. It is off by default. Turn it on from code or
with `PYSPOKES_TRACK_RESOLUTIONS=1`:

```python
from pyspokes import get_resolutions, get_spoke, track_resolutions

track_resolutions()

get_spoke(Notifier)
get_spoke(Notifier, name="email")
get_spoke(Clock, name="utc", default=lambda: None)

for requested, resolutions in get_resolutions().items():
    print(requested.__name__, resolutions)
```

```text
Notifier [Resolution(spoke_class=<class 'notify_app.channels.SlackNotifier'>, name=None, used_default=False), Resolution(spoke_class=<class 'notify_app.channels.EmailNotifier'>, name='email', used_default=False)]
Clock [Resolution(spoke_class=None, name='utc', used_default=True)]
```

Each `Resolution` holds the class that was returned, the name that was asked
for, and whether the default was used. Identical resolutions are recorded
once.

## Common problems

### A spoke is not found

Work down this list:

1. Is the package installed in *this* environment? `pip show notify-app`.
2. Does the inventory show it as `loaded`? If the reason is
   `The package has no spokes.yaml file.`, the file was not shipped; see
   [Shipping the file](declaring-spokes.md#shipping-the-file).
3. Is the spoke `valid` in the inventory? If not, the `reason` is the import
   error.
4. Does the type match? A factory answers to its return annotation, not to the
   class it builds.
5. Is a filter active? Check `PYSPOKES_ONLY_PACKAGES` and `PYSPOKES_ONLY_SPOKES`.

### A spoke was skipped at import

A wrong `path` produces a warning and an invalid entry in the inventory. The
other spokes still load:

```text
WARNING Skipping spoke channels.PagerNotifier of package notify_app (/work/notify-app/notify_app/spokes.yaml): Cannot import PagerNotifier from notify_app.channels: AttributeError: module 'notify_app.channels' has no attribute 'PagerNotifier'
```

The same warning appears when the module exists but one of *its* imports
fails, for example an optional dependency that is not installed. The
exception at the end of the line tells the two apart.

### A malformed entry

```text
WARNING /work/notify-app/notify_app/spokes.yaml: entry 4 of package notify_app is invalid: 'path' must be a non-empty string.
```

Entries are numbered from zero.

### The wrong implementation is returned

Turn on `INFO` logging and read the `source` line of the resolution: it shows
the name and priority of the spoke that won. Then list the competitors with
`spokes_by_name(Notifier)`.

### `SpokeRawMismatchError`

```text
The spoke for type <class 'Clock'> is declared raw, so it cannot be requested with raw=False.
```

The spoke was declared with `raw: true` and the call insists on an instance.
Drop `raw=False` and instantiate the class yourself, or change the
declaration.
