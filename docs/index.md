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
- Prefer to learn by building? The two tutorials go further: a
  [spoke package](tutorial-first-spoke-package.md) split across distributions,
  then an [application](tutorial-using-spokes.md) that consumes it.
- Writing a package that provides implementations? Read
  [Declaring spokes](declaring-spokes.md).
- Writing the application that consumes them? Read
  [Resolving spokes](resolving-spokes.md).
- Wondering whether it fits your case? [Examples](examples.md) shows six
  business situations.
- Something is not picked up? Go to [Inspecting and debugging](inspecting.md).
- Curious about the reasoning? Read the [design philosophy](design-philosophy.md).
  Unsure about a word? See the [glossary](glossary.md).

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
:caption: Tutorials
:hidden:

tutorial-first-spoke-package
tutorial-using-spokes
```

```{toctree}
:maxdepth: 2
:caption: Reference
:hidden:

api
cli-and-configuration
internals
design-philosophy
glossary
changelog
```
