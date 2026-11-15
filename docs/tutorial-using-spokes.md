# Tutorial: using spokes in an application

The [first tutorial](tutorial-first-spoke-package.md) was about providing
spokes. This one is about consuming them. You will write `welcome.py`, a small
command-line program that greets the people named on its command line, and
make it behave well when a style is configured, when the configured style does
not exist, and when no greeter is installed at all. Then you will test it
without installing anything.

You need the `greet-tutorial` directory from the first tutorial, with
`greet-core` and `greet-english` installed. The outputs below assume the
`emoji` package from its last step is installed too.

## 1. Resolve inside a function

Start with the smallest program that works:

```python
# welcome.py
import sys

from greet_core.greeter import Greeter
from pyspokes import get_spoke


def main() -> None:
    greeter = get_spoke(Greeter, required=True)
    for name in sys.argv[1:]:
        print(greeter.greet(name))


if __name__ == "__main__":
    main()
```

```text
$ python welcome.py Ada Grace
Hey Ada, what's up?
Hey Grace, what's up?
```

The `get_spoke` call sits inside `main`, not at the top of the module. The hub
scans the installed packages on the first request, so a request at import time
makes importing your module pay for the scan, and makes it too late for a test
to call `disable_discovery()` first. Resolve when the program starts doing
work, then pass the result to whatever needs it.

## 2. Let configuration choose

Names exist so that something outside the code can choose between
implementations. Read the style from an environment variable:

```python
import os


def main() -> None:
    greeter = get_spoke(Greeter, name=os.getenv("GREETING_STYLE"), required=True)
    for name in sys.argv[1:]:
        print(greeter.greet(name))
```

```text
$ GREETING_STYLE=formal python welcome.py Ada
Good day, Ada.
$ python welcome.py Ada
Hey Ada, what's up?
```

When the variable is unset, `name` is `None`, which means "any name": the hub
falls back on priority. One line covers both the configured and the
unconfigured case.

## 3. Fail with a useful message

A typo in the configuration currently ends in a traceback:

```text
$ GREETING_STYLE=pirate python welcome.py Ada
...
pyspokes.exceptions.SpokeNotFoundError: No spoke found for required type <class 'greet_core.greeter.Greeter'> named 'pirate'.
```

The error is accurate, but the person who mistyped the style would rather see
the styles that exist. `spokes_by_name` gives them. Move the choice into its
own function:

```python
from pyspokes import get_spoke, spokes_by_name


def pick_greeter(style: str | None) -> Greeter:
    greeter = get_spoke(Greeter, name=style)
    if greeter is not None:
        return greeter
    installed = sorted(name for name in spokes_by_name(Greeter) if name is not None)
    raise SystemExit(f"Unknown greeting style {style!r}. Installed styles: {', '.join(installed) or 'none'}")
```

```text
$ GREETING_STYLE=pirate python welcome.py Ada
Unknown greeting style 'pirate'. Installed styles: casual, emoji, formal
```

Without `required=True`, a request that finds nothing returns `None`, and the
application decides what that means.

## 4. Keep working when nothing is installed

An unknown style is a mistake. No style configured and no greeter installed is
not: the program can still do something sensible. Give it a built-in fallback
for that case only:

```python
class PlainGreeter(Greeter):
    def greet(self, name: str) -> str:
        return f"Hello {name}."


def pick_greeter(style: str | None) -> Greeter:
    greeter = get_spoke(Greeter, name=style)
    if greeter is not None:
        return greeter
    if style is None:
        return PlainGreeter()
    installed = sorted(name for name in spokes_by_name(Greeter) if name is not None)
    raise SystemExit(f"Unknown greeting style {style!r}. Installed styles: {', '.join(installed) or 'none'}")
```

To see the fallback without uninstalling anything, tell the hub to ignore
every package:

```text
$ PYSPOKES_ONLY_PACKAGES=nothing python welcome.py Ada
Hello Ada.
```

When the fallback does not depend on anything else, `get_spoke` can supply it
directly. `default` is a callable, used only when no spoke matches:

```python
greeter = get_spoke(Greeter, default=PlainGreeter)
```

Choose between the three behaviours on purpose:

| The spoke is | Use | When nothing matches |
|--------------|-----|----------------------|
| optional, and the code can do without | nothing | `None` |
| optional, with a built-in substitute | `default=` | the substitute |
| essential | `required=True` | `SpokeNotFoundError` |

## 5. Make the hub a parameter

`pick_greeter` talks to the shared hub, which sees whatever is installed on
the machine running it. That makes it hard to test. Pass the hub in, with the
shared one as the default:

```python
# welcome.py
import os
import sys

from greet_core.greeter import Greeter
from pyspokes import Hub
from pyspokes import hub as shared_hub


class PlainGreeter(Greeter):
    def greet(self, name: str) -> str:
        return f"Hello {name}."


def pick_greeter(style: str | None, hub: Hub = shared_hub) -> Greeter:
    greeter = hub.get_spoke(Greeter, name=style)
    if greeter is not None:
        return greeter
    if style is None:
        return PlainGreeter()
    installed = sorted(name for name in hub.spokes_by_name(Greeter) if name is not None)
    raise SystemExit(f"Unknown greeting style {style!r}. Installed styles: {', '.join(installed) or 'none'}")


def main() -> None:
    greeter = pick_greeter(os.getenv("GREETING_STYLE"))
    for name in sys.argv[1:]:
        print(greeter.greet(name))


if __name__ == "__main__":
    main()
```

The module-level `get_spoke` and `spokes_by_name` are methods of that shared
hub, so the program behaves exactly as before.

## 6. Test without installing anything

A test builds its own hub, turns discovery off, and registers exactly the
spokes it needs:

```python
# tests/test_welcome.py
import pytest
from greet_core.greeter import Greeter
from pyspokes import Hub

from welcome import PlainGreeter, pick_greeter


class FakeGreeter(Greeter):
    def greet(self, name: str) -> str:
        return f"fake {name}"


@pytest.fixture
def hub() -> Hub:
    hub = Hub()
    hub.disable_discovery()
    return hub


def test_uses_what_is_registered(hub):
    hub.register_spoke(FakeGreeter, name="fake")
    assert pick_greeter(None, hub).greet("Ada") == "fake Ada"
    assert pick_greeter("fake", hub).greet("Ada") == "fake Ada"


def test_falls_back_when_nothing_is_registered(hub):
    assert isinstance(pick_greeter(None, hub), PlainGreeter)


def test_unknown_style_lists_what_is_installed(hub):
    hub.register_spoke(FakeGreeter, name="fake")
    with pytest.raises(SystemExit, match="Installed styles: fake"):
        pick_greeter("pirate", hub)
```

Add an empty `tests/__init__.py` next to it, then:

```text
$ pip install pytest
$ python -m pytest -q tests
...                                                                      [100%]
3 passed in 0.02s
```

Each test gets a fresh hub, so nothing leaks from one test to the next and the
result does not depend on what happens to be installed.

```{note}
`register_spoke` re-imports a class from the module it was defined in. Put
test modules in a package, as above, or define the fake inside the test
function. A class defined at the top level of a standalone module that is not
a package fails to register with a `SpokeLoadError`.
```

## Two more things worth knowing

### Instances are shared

The hub builds each spoke once and hands out the same object afterwards:

```python
first = get_spoke(Greeter, name="formal")
second = get_spoke(Greeter, name="formal")
first is second  # True
```

Treat a spoke as a long-lived service and keep per-request state out of it.
When you need a fresh object each time, ask for the class with `raw=True` and
build it yourself:

```python
formal_class = get_spoke(Greeter, name="formal", raw=True)
formal_class() is formal_class()  # False
```

### Looping over every spoke

`get_spokes` returns `None`, not an empty list, when nothing matches. Give it
a default whenever you loop, and decide what one failing spoke should do to
the others:

```python
for greeter in get_spokes(Greeter, default=lambda: []):
    try:
        print(greeter.greet("Ada"))
    except Exception as error:
        print(f"{type(greeter).__name__} failed: {error}", file=sys.stderr)
```

```text
Hey Ada, what's up?
Hello Ada 👋
Good day, Ada.
```

The order is highest priority first.

## What you learned

- Resolve spokes when the program starts working, not at import time.
- `name=None` means "any", so a configuration value can be passed straight
  through.
- `None`, `default=` and `required=True` are three different answers to
  "what if nothing is installed"; pick one deliberately.
- `spokes_by_name` turns a failed lookup into a helpful message.
- A function that takes the hub as a parameter can be tested with a private
  `Hub` and `register_spoke`.

## Next

- [Resolving spokes](resolving-spokes.md) is the reference for everything
  `get_spoke` and `get_spokes` accept.
- [Examples](examples.md) shows the same patterns in larger settings.
- [Inspecting and debugging](inspecting.md) covers logs and resolution
  tracking for a running application.
