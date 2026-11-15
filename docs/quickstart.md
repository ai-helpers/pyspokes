# Quickstart

This page builds a small notification service: one interface, three channels,
and an application that picks a channel without importing any of them.

## Install

PySpokes needs Python 3.13 or later.

```bash
pip install pyspokes          # the library
pip install "pyspokes[cli]"   # the library and the `pyspokes-cli` command
```

The library depends only on PyYAML. The `cli` extra adds Typer and Rich for the
[command-line tools](cli-and-configuration.md).

## 1. Define the interface

The hub resolves by type, so start with the type the application will ask for.

```python
# notify_app/notifier.py
from abc import ABC, abstractmethod


class Notifier(ABC):
    """Deliver a short message to a person."""

    @abstractmethod
    def send(self, recipient: str, message: str) -> str: ...
```

## 2. Write the implementations

```python
# notify_app/channels.py
from notify_app.notifier import Notifier


class EmailNotifier(Notifier):
    def send(self, recipient: str, message: str) -> str:
        return f"email to {recipient}: {message}"


class SlackNotifier(Notifier):
    def send(self, recipient: str, message: str) -> str:
        return f"slack DM to {recipient}: {message}"


class SmsNotifier(Notifier):
    def __init__(self, sender: str = "+10000000000"):
        self.sender = sender

    def send(self, recipient: str, message: str) -> str:
        return f"sms from {self.sender} to {recipient}: {message}"


def make_sms_notifier() -> Notifier:
    return SmsNotifier(sender="+15550100")
```

Nothing here mentions PySpokes. A spoke is an ordinary class, or a function
that returns an instance.

## 3. Declare them as spokes

Add a `spokes.yaml` file at the root of the package, next to `__init__.py`:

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

Make sure the file ships with the package. With setuptools:

```toml
# pyproject.toml
[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[project]
name = "notify-app"
version = "0.1.0"
requires-python = ">=3.13"
dependencies = ["pyspokes"]

[tool.setuptools]
packages = ["notify_app"]

[tool.setuptools.package-data]
notify_app = ["spokes.yaml"]
```

Then install the package (`pip install -e .` is enough while developing).

## 4. Ask the hub

```python
# main.py
from notify_app.notifier import Notifier
from pyspokes import get_spoke, get_spokes

notifier = get_spoke(Notifier)
print(notifier.send("ada", "build finished"))

email = get_spoke(Notifier, name="email")
print(email.send("ada", "build finished"))

for channel in get_spokes(Notifier):
    print(type(channel).__name__)
```

```text
$ python main.py
slack DM to ada: build finished
email to ada: build finished
SlackNotifier
EmailNotifier
SmsNotifier
```

What happened:

- `get_spoke(Notifier)` returned the Slack channel because it has the highest
  `priority` (5; the others default to 1).
- `get_spoke(Notifier, name="email")` narrowed the candidates to one name.
- `get_spokes(Notifier)` returned an instance of every channel, highest
  priority first. The third one came from the `make_sms_notifier` factory.

## 5. Check what the hub sees

With the `cli` extra installed:

```text
$ pyspokes-cli status main.py
┏━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━┓
┃ Spoke type ┃ Required ┃ Has default ┃ Name    ┃ Status  ┃
┡━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━┩
│ Notifier   │ False    │ False       │ N/A     │ success │
│ Notifier   │ False    │ False       │ 'email' │ success │
│ Notifier   │ False    │ False       │ N/A     │ success │
└────────────┴──────────┴─────────────┴─────────┴─────────┘
```

Each row is one `get_spoke` / `get_spokes` call found in `main.py`, with
whether the hub could satisfy it. See [Inspecting and debugging](inspecting.md)
for the other tools.

## Next

- [Declaring spokes](declaring-spokes.md) covers every field of `spokes.yaml`,
  factories, and registration from code.
- [Resolving spokes](resolving-spokes.md) covers names, priorities, defaults
  and required spokes.
