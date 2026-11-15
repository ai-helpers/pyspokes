# Declaring spokes

A spoke is something the hub can hand out when an application asks for a type.
There are two ways to make one known to the hub: a `spokes.yaml` file shipped
with a package, or a `register_spoke` call at runtime.

## The `spokes.yaml` file

Put the file at the root of the import package, next to `__init__.py`. It is a
YAML list with one entry per spoke:

```yaml
# notify_app/spokes.yaml
- path: channels.EmailNotifier
  name: email

- path: channels.SlackNotifier
  name: slack
  priority: 5

- path: channels.make_sms_notifier
  name: sms
```

| Field      | Type    | Default  | Meaning                                                        |
|------------|---------|----------|----------------------------------------------------------------|
| `path`     | string  | required | Where the class or function lives, relative to the package.    |
| `name`     | string  | none     | A label applications can filter on.                            |
| `priority` | integer | `1`      | Higher wins when several spokes match the same request.        |
| `raw`      | boolean | `false`  | Hand out the class or function itself instead of calling it.   |

### `path`

The last segment is the attribute, everything before it is the module, and the
whole thing is relative to the package that owns the file:

| `path` in `notify_app/spokes.yaml` | What the hub imports                         |
|------------------------------------|----------------------------------------------|
| `channels.EmailNotifier`           | `EmailNotifier` from `notify_app.channels`   |
| `backends.sms.TwilioNotifier`      | `TwilioNotifier` from `notify_app.backends.sms` |
| `EmailNotifier`                    | `EmailNotifier` from `notify_app` itself     |

The last form only works if `notify_app/__init__.py` exports the name.

### `name`

Names are free-form strings. Several spokes can share a name; the hub then
falls back on `priority`. A spoke without a name is *unnamed*, which is a
category of its own that applications can ask for explicitly (see
[Resolving spokes](resolving-spokes.md#by-name)).

### `priority`

Any integer, negative included. The hub sorts candidates from highest to
lowest. A value that is not an integer does not invalidate the entry: the hub
logs a warning and uses `1`.

### `raw`

By default the hub *calls* the target and hands out the result, so a class
becomes an instance. With `raw: true` the application receives the class or
function untouched and decides when and how to call it. Use it when the
constructor needs arguments only the application knows:

```yaml
- path: channels.SmsNotifier
  name: sms-class
  raw: true
```

```python
sms_class = get_spoke(Notifier, name="sms-class")
notifier = sms_class(sender="+15550100")
```

### Invalid entries

An entry that is not a mapping, has no `path`, has a non-boolean `raw`, or
contains an unknown field is skipped with a warning. The rest of the file still
loads. [`pyspokes-cli inventory`](inspecting.md#inventory-what-is-installed) lists
every skipped entry with the reason.

A misspelled field is named in the warning, along with the fields that exist:

```text
WARNING /work/notify-app/notify_app/spokes.yaml: entry 3 of package notify_app is invalid: unknown field 'colour'. Allowed fields are 'path', 'name', 'priority', 'raw'.
```

## What can be a spoke

### A class

The hub instantiates it with no arguments the first time it is requested, and
keeps that instance. Every later request for the same spoke returns the same
object:

```python
get_spoke(Notifier, name="email") is get_spoke(Notifier, name="email")  # True
```

If you need a fresh object per request, declare the spoke `raw` and
instantiate it yourself.

### A factory function

A function is called with no arguments and its return value is the spoke. The
hub needs to know what type it produces *without calling it*, so annotate the
return type:

```python
def make_sms_notifier() -> Notifier:
    return SmsNotifier(sender="+15550100")
```

The annotation is the type the hub matches against. `make_sms_notifier` above
answers a request for `Notifier`, but not a request for `SmsNotifier`, even
though that is what it builds.

A factory without a return annotation still works, with a cost: the hub calls
it during discovery to look at what comes back, and logs a warning telling you
to add the annotation.

### A generator function

If the target returns a generator, each request advances it by one step and
hands out the yielded value. This is the one case where repeated requests for
the same spoke return different objects.

## Registering from code

`register_spoke` adds a spoke without any file. It takes the class or function
and the same options as a `spokes.yaml` entry:

```python
from pyspokes import register_spoke

register_spoke(PagerNotifier, name="pager", priority=10)
register_spoke(make_sms_notifier, name="sms")
register_spoke(SmsNotifier, name="sms-class", raw=True)
```

This is the way to register something defined in a script, a notebook or a
test, where there is no installed package to carry a `spokes.yaml`.

Registered spokes and discovered spokes live side by side. To use *only* what
you register, turn discovery off before the first request:

```python
from pyspokes import disable_discovery, register_spoke

disable_discovery()
register_spoke(FakeNotifier)
```

`disable_discovery` has no effect once the hub has already scanned the
environment, and logs a warning to say so.

## Shipping the file

`spokes.yaml` is data, so build backends leave it out unless told otherwise.

**setuptools**

```toml
[tool.setuptools.package-data]
notify_app = ["spokes.yaml"]
```

Other backends such as hatchling, uv_build and poetry-core generally include
non-Python files that sit inside the package directory; check the wheel to be sure.

To confirm the file made it into the wheel:

```bash
unzip -l dist/notify_app-*.whl | grep spokes.yaml
```

## Declaring the package through an entry point

Discovery normally inspects every installed distribution. A package can
instead announce itself, which lets the hub find it from metadata alone:

```toml
[project.entry-points.pyspokes]
definitions = "notify_app"
```

The value is the import package that contains `spokes.yaml`. Several packages
can be listed, separated by commas. The file must sit at the root of each
listed package. See [Internals](internals.md#how-discovery-works) for the
order in which the hub looks.
