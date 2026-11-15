# Tutorial: your first spoke package

The [quickstart](quickstart.md) keeps the interface, the implementations and
the application in one package. Real projects split them: one package owns the
interface, others provide implementations, and the application depends only on
the first. This tutorial builds that split and shows what it buys you.

You will:

- create a *core* package that owns an interface,
- create a *provider* package that ships two spokes,
- change what the application gets by installing a second provider,
- see what happens when a spoke cannot be imported.

It takes about fifteen minutes. You need Python 3.13 or later.

## Set up

Create a working directory and a virtual environment, then install PySpokes
with its command-line tools:

```bash
mkdir greet-tutorial && cd greet-tutorial
python -m venv .venv && source .venv/bin/activate
pip install "pyspokes[cli]"
```

By the end of the tutorial the directory will look like this:

```text
greet-tutorial/
├── app.py
├── greet-core/
│   ├── pyproject.toml
│   └── greet_core/
│       ├── __init__.py
│       └── greeter.py
├── greet-english/
│   ├── pyproject.toml
│   └── greet_english/
│       ├── __init__.py
│       ├── greeters.py
│       └── spokes.yaml
└── greet-loud/
    ├── pyproject.toml
    └── greet_loud/
        ├── __init__.py
        ├── greeters.py
        └── spokes.yaml
```

## 1. The core package owns the interface

The core package holds the type the application will ask for. It has no
spokes and does not depend on PySpokes.

```python
# greet-core/greet_core/greeter.py
from abc import ABC, abstractmethod


class Greeter(ABC):
    """Say hello to someone."""

    @abstractmethod
    def greet(self, name: str) -> str: ...
```

Add an empty `greet-core/greet_core/__init__.py`, and a `pyproject.toml`:

```toml
# greet-core/pyproject.toml
[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[project]
name = "greet-core"
version = "0.1.0"
requires-python = ">=3.13"

[tool.setuptools]
packages = ["greet_core"]
```

Install it in editable mode:

```bash
pip install -e greet-core
```

## 2. The application asks for the interface

Write the application now, before any implementation exists:

```python
# app.py
from greet_core.greeter import Greeter
from pyspokes import get_spoke, get_spokes

greeter = get_spoke(Greeter, required=True)
print(greeter.greet("Ada"))

formal = get_spoke(Greeter, name="formal")
print(formal.greet("Ada"))

for each in get_spokes(Greeter):
    print(type(each).__name__)
```

Run it:

```text
$ python app.py
Traceback (most recent call last):
  ...
pyspokes.exceptions.SpokeNotFoundError: No spoke found for required type <class 'greet_core.greeter.Greeter'>.
```

That is the expected result. The application imports `greet_core` only, and
nothing installed provides a `Greeter` yet. `required=True` turned "nothing
found" into an error instead of `None`.

## 3. A provider package ships the spokes

The provider implements the interface. It is ordinary Python: nothing in it
imports PySpokes.

```python
# greet-english/greet_english/greeters.py
from greet_core.greeter import Greeter


class CasualGreeter(Greeter):
    def greet(self, name: str) -> str:
        return f"Hey {name}, what's up?"


class FormalGreeter(Greeter):
    def greet(self, name: str) -> str:
        return f"Good day, {name}."
```

What makes these classes spokes is a `spokes.yaml` file at the root of the
package, next to an empty `__init__.py`:

```yaml
# greet-english/greet_english/spokes.yaml
- path: greeters.CasualGreeter
  name: casual
  priority: 5

- path: greeters.FormalGreeter
  name: formal
```

Each `path` is relative to the package: `greeters.CasualGreeter` means
`CasualGreeter` in `greet_english.greeters`.

The `pyproject.toml` must ship the YAML file with the package:

```toml
# greet-english/pyproject.toml
[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[project]
name = "greet-english"
version = "0.1.0"
requires-python = ">=3.13"
dependencies = ["greet-core"]

[tool.setuptools]
packages = ["greet_english"]

[tool.setuptools.package-data]
greet_english = ["spokes.yaml"]
```

Install it and run the application again, unchanged:

```text
$ pip install -e greet-english
$ python app.py
Hey Ada, what's up?
Good day, Ada.
CasualGreeter
FormalGreeter
```

- `get_spoke(Greeter)` returned the casual greeter: priority 5 beats the
  default priority of 1.
- `get_spoke(Greeter, name="formal")` picked one spoke by name.
- `get_spokes(Greeter)` returned both, highest priority first.

## 4. Ask the hub what it sees

`pyspokes-cli status` finds every `get_spoke` and `get_spokes` call in a file
and reports whether the hub can answer it:

```text
$ pyspokes-cli status app.py
Hey Ada, what's up?
Good day, Ada.
CasualGreeter
FormalGreeter
┏━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━┓
┃ Spoke type ┃ Required ┃ Has default ┃ Name     ┃ Status  ┃
┡━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━┩
│ Greeter    │ True     │ False       │ N/A      │ success │
│ Greeter    │ False    │ False       │ 'formal' │ success │
│ Greeter    │ False    │ False       │ N/A      │ success │
└────────────┴──────────┴─────────────┴──────────┴─────────┘
```

The command executes the file to resolve the types it mentions, which is why
the script's own output appears above the table. Point it at code you trust.

## 5. Change the result by installing a package

Create a second provider with a single, higher-priority spoke:

```python
# greet-loud/greet_loud/greeters.py
from greet_core.greeter import Greeter


class LoudGreeter(Greeter):
    def greet(self, name: str) -> str:
        return f"HELLO {name.upper()}!!!"
```

```yaml
# greet-loud/greet_loud/spokes.yaml
- path: greeters.LoudGreeter
  name: loud
  priority: 10
```

Its `pyproject.toml` is the one from `greet-english` with `greet-english`
replaced by `greet-loud` and `greet_english` by `greet_loud`. Add an empty
`greet-loud/greet_loud/__init__.py`, then:

```text
$ pip install -e greet-loud
$ python app.py
HELLO ADA!!!
Good day, Ada.
LoudGreeter
CasualGreeter
FormalGreeter
```

The first line changed and `app.py` did not. The hub now has three candidates
for `Greeter`, and priority 10 wins. Uninstall the package and the previous
behaviour comes back:

```text
$ pip uninstall -y greet-loud
$ python app.py
Hey Ada, what's up?
Good day, Ada.
CasualGreeter
FormalGreeter
```

This is the point of the split: the set of implementations is decided by what
is installed, and the application never lists them.

## 6. A spoke that cannot be imported

Add a third greeter to `greet-english` that needs a package you have not
installed:

```python
# greet-english/greet_english/fancy.py
import emoji

from greet_core.greeter import Greeter


class EmojiGreeter(Greeter):
    def greet(self, name: str) -> str:
        return emoji.emojize(f"Hello {name} :waving_hand:")
```

Declare it at the end of `greet-english/greet_english/spokes.yaml`:

```yaml
- path: fancy.EmojiGreeter
  name: emoji
  priority: 2
```

Run the application:

```text
$ python app.py
Skipping spoke fancy.EmojiGreeter of package greet_english (/work/greet-tutorial/greet-english/greet_english/spokes.yaml): Cannot import EmojiGreeter from greet_english.fancy: ModuleNotFoundError: No module named 'emoji'
Hey Ada, what's up?
Good day, Ada.
CasualGreeter
FormalGreeter
```

The broken spoke is skipped with a warning and the other two still work. One
spoke that fails to import does not take the rest of the package down.

The inventory keeps the reason, which is useful when the warning scrolled by
long ago:

```text
$ pyspokes-cli inventory | jq '.greet_english.spokes["fancy.EmojiGreeter"]'
{
  "def": {
    "path": "fancy.EmojiGreeter",
    "name": "emoji",
    "priority": 2
  },
  "valid": false,
  "reason": "Cannot import EmojiGreeter from greet_english.fancy: ModuleNotFoundError: No module named 'emoji'"
}
```

Install the missing dependency and the spoke appears:

```text
$ pip install emoji
$ python app.py
Hey Ada, what's up?
Good day, Ada.
CasualGreeter
EmojiGreeter
FormalGreeter
```

This is how optional integrations work with PySpokes: declare the spoke
unconditionally, and it becomes available when its dependencies are present.

## What you built

- `greet-core` owns the `Greeter` interface and knows nothing about PySpokes.
- `greet-english` and `greet-loud` provide implementations and declare them in
  a `spokes.yaml`.
- `app.py` asks the hub for a `Greeter` and imports neither provider.

Keep the directory: the [next tutorial](tutorial-using-spokes.md) builds an
application on top of it.

## If something went wrong

| Symptom | Likely cause |
|---------|--------------|
| `SpokeNotFoundError` after installing the provider | The provider is not installed in the environment that runs `app.py`, or `spokes.yaml` is not at the root of the package. Check `pyspokes-cli inventory`. |
| `Cannot import ... ModuleNotFoundError` in a warning | The `path` in `spokes.yaml` does not match the module and class names. It is relative to the package: `greeters.CasualGreeter`, not `greet_english.greeters.CasualGreeter`. |
| Works in editable mode but not from a wheel | The wheel does not contain `spokes.yaml`. Check the `package-data` section and run `unzip -l dist/*.whl`. |
| A different greeter than expected | Another installed package provides a `Greeter` with a higher priority. |

[Inspecting and debugging](inspecting.md#common-problems) covers each of
these in more detail.
