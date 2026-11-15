# Resolving spokes

The application side of PySpokes is two functions. `get_spoke` returns one
implementation of a type, `get_spokes` returns all of them.

```python
from notify_app.notifier import Notifier
from pyspokes import get_spoke, get_spokes

notifier = get_spoke(Notifier)
channels = get_spokes(Notifier)
```

The examples on this page use the three channels declared in the
[quickstart](quickstart.md): `email` (priority 1), `slack` (priority 5) and
`sms` (priority 1, built by a factory).

## How a request is matched

1. **By type.** A spoke is a candidate if its type is the requested type or a
   subclass of it. For a factory, "its type" is the return annotation.
2. **By name**, if the request gives one.
3. **By priority.** Candidates are sorted from highest to lowest. `get_spoke`
   takes the first; `get_spokes` returns them all in that order.

Two candidates with the same priority keep the order in which they were
found, which depends on the environment. If the choice matters, give them
different priorities or different names.

## By type

Ask for the interface and you get any implementation; ask for a concrete class
and you get that class or its subclasses.

```python
get_spoke(Notifier)        # SlackNotifier instance (highest priority)
get_spoke(EmailNotifier)   # EmailNotifier instance
```

Passing `type` itself matches every spoke whose type is a class, whatever it
inherits from. That includes factories, since they answer to the class in their
return annotation.

## By name

```python
get_spoke(Notifier, name="email")    # only spokes named "email"
get_spokes(Notifier, name="email")   # the same, as a list
```

Leaving `name` out means "any name, or none". To ask specifically for spokes
that were declared *without* a name, pass the `UNNAMED` constant:

```python
from pyspokes import UNNAMED, get_spokes

get_spokes(Notifier, name=UNNAMED)
```

A common pattern is to let configuration choose the name and fall back on
priority when nothing is configured:

```python
import os

notifier = get_spoke(Notifier, name=os.getenv("NOTIFY_CHANNEL"))
```

`name=None` and no `name` at all are the same request.

## When nothing matches

By default a request that finds nothing returns `None`:

```python
get_spoke(Clock)    # None
get_spokes(Clock)   # None, not an empty list
```

### Provide a default

`default` is a callable, evaluated only if no spoke matches:

```python
notifier = get_spoke(Notifier, name="pager", default=lambda: EmailNotifier())
channels = get_spokes(Clock, default=lambda: [])
```

Use `default=lambda: []` with `get_spokes` whenever you intend to loop over
the result.

### Require a spoke

```python
from pyspokes import SpokeNotFoundError

try:
    notifier = get_spoke(Notifier, name="pager", required=True)
except SpokeNotFoundError as error:
    raise SystemExit(f"Install a pager channel first: {error}")
```

```text
No spoke found for required type <class 'notify_app.notifier.Notifier'> named 'pager'.
```

`SpokeNotFoundError` is also a `ValueError`. `required` exists on `get_spoke`
only.

## Instances or raw targets

What you receive depends on how the spoke was declared and on the `raw`
argument:

| Spoke declared | `raw` omitted          | `raw=True`              | `raw=False`              |
|----------------|------------------------|-------------------------|--------------------------|
| normally       | instance               | the class or function   | instance                 |
| `raw: true`    | the class or function  | the class or function   | `SpokeRawMismatchError`  |

```python
get_spoke(Notifier, name="email")             # <EmailNotifier object>
get_spoke(Notifier, name="email", raw=True)   # <class 'EmailNotifier'>
get_spoke(Notifier, name="sms", raw=True)     # <function make_sms_notifier>
```

`raw=True` is how you get a class to instantiate with your own arguments, or
to list what is available without building anything. `raw=False` is an
assertion: "I expect a ready-made instance", and the hub raises rather than
hand you a class you did not expect.

## Instances are shared

The hub builds each spoke once and returns the same object afterwards. Treat
spokes as long-lived services, and do not store per-request state on them.

## Seeing every candidate

`spokes_by_name` groups the candidates for a type by name, each group sorted
by priority. It returns copies of the hub's internal bindings, so it is safe
to inspect:

```python
from pyspokes import spokes_by_name

for name, bindings in spokes_by_name(Notifier).items():
    print(name, [binding.def_.path for binding in bindings])
```

```text
slack ['channels.SlackNotifier']
email ['channels.EmailNotifier']
sms ['channels.make_sms_notifier']
```

Unnamed spokes are grouped under the key `None`.

## Using your own hub

The module-level functions are methods of a shared `Hub` instance, exported as
`pyspokes.hub`. Create your own when you need isolation, typically in tests:

```python
from pyspokes import Hub

hub = Hub()
hub.disable_discovery()
hub.register_spoke(FakeNotifier)

assert isinstance(hub.get_spoke(Notifier), FakeNotifier)
```

A `Hub` scans the environment the first time it is asked for something, not
when it is created, and scans only once.
