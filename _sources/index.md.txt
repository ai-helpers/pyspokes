# PySpokes

**PySpokes** is a plugin system for Python built around one picture: your
application is the *hub*, and every implementation it can plug in is a *spoke*.

A package lists its spokes in a `spokes.yaml` file. The application never
imports them. It asks the hub for an interface and gets back whichever
implementation is installed:

```python
from notify_app.notifier import Notifier
from pyspokes import get_spoke

notifier = get_spoke(Notifier)
notifier.send("ada", "build finished")
```

Which `Notifier` that is depends on what is installed, not on this code.
Shipping a new channel means publishing a package with a `spokes.yaml`; the
two lines above stay as they are.

## Where to go next

- New here? The [quickstart](quickstart.md) builds the notification example
  from scratch in a few minutes.
- Writing a package that provides implementations? Read
  [Declaring spokes](declaring-spokes.md).
- Writing the application that consumes them? Read
  [Resolving spokes](resolving-spokes.md).
- Wondering whether it fits your case? [Examples](examples.md) shows six
  business situations.
- Something is not picked up? Go to [Inspecting and debugging](inspecting.md).

```{toctree}
:maxdepth: 2
:caption: Guide
:hidden:

quickstart
declaring-spokes
resolving-spokes
examples
inspecting
```

```{toctree}
:maxdepth: 2
:caption: Reference
:hidden:

api
cli-and-configuration
internals
changelog
```
