# Design philosophy

Why PySpokes works the way it does: the principles, the alternatives set
aside, and what each choice costs.

For *how* the hub works, see [Internals](internals.md).

## Principles

### 1. A small surface

**Principle:** answer one question, "which implementation of this type is
installed?", and leave the rest to the application.

**In practice:**

- Two functions for applications: `get_spoke` and `get_spokes`
- One file for providers: `spokes.yaml`
- No container to configure, no decorators to apply
- A provider's code does not import PySpokes

**Trade-offs:**

- ✅ Quick to learn, little to maintain
- ❌ No constructor wiring
- ❌ No lifetime management, no start and stop of services

---

### 2. The type is the contract

**Principle:** a request names a type; a spoke matches if it is that type or a
subclass.

**In practice:**

- No string keys to keep in sync between provider and application
- Both sides import the same interface
- A rename is a refactoring the tools already understand
- The result is typed: `get_spoke(Greeter)` is inferred as `Greeter | None`

**Trade-offs:**

- ✅ Type-safe, with IDE completion
- ❌ A factory function must annotate its return type
- ❌ No structural typing: a spoke must inherit from the requested type

---

### 3. Installing is configuring

**Principle:** a package that ships a `spokes.yaml` is picked up when it is
installed.

**In practice:**

- The application does not register, import or list the package
- A team can publish an implementation without a change to the application

**Trade-offs:**

- ✅ Zero configuration for the application
- ❌ Discovery is implicit: the result depends on the environment
- ❌ The first request pays for a scan

**Mitigation:**

- `pyspokes-cli inventory` shows what the environment provides
- `PYSPOKES_ONLY_PACKAGES` and `PYSPOKES_ONLY_SPOKES` narrow the scan
- `disable_discovery()` switches it off

---

### 4. Selection is explicit

**Principle:** discovery is automatic; the choice between candidates is not
left to chance.

**In practice:**

- One rule, one order: type, then name, then priority
- Nothing depends on installation order or import order
- One stated exception: candidates with the same priority keep the order in
  which they were found
- The provider states what matters with a priority or a name

**Every choice can be explained afterwards:**

- `INFO` logs
- [Resolution tracking](inspecting.md#resolution-tracking)
- The `check` command

---

### 5. Work is deferred

**Principle:** do nothing until it is needed.

**In practice:**

- Importing `pyspokes` does nothing
- The scan runs on the first request, and only once
- A class is instantiated the first time it is requested, not when it is
  discovered

**Not deferred, on purpose:**

- A spoke's module is imported during the scan, so a broken spoke is reported
  once, up front
- A factory without a return annotation is called during the scan: it is the
  only way to learn its type

---

### 6. One broken spoke does not break the rest

**Principle:** skip what is broken, load everything else.

**In practice:**

- A malformed entry is skipped with a warning
- So is a spoke whose module fails to import
- The rest of the file and the other packages still load
- A request that finds nothing returns `None`, unless the caller passed a
  `default` or set `required=True`

**Trade-offs:**

- ✅ The application degrades instead of crashing
- ❌ A problem can pass unnoticed: a warning in a log, and the next candidate
  takes the place

**Mitigation:**

- `required=True` for what the application cannot do without
- `pyspokes-cli check` in CI to catch the rest before deployment

## Decisions

### Why a YAML file

**Alternatives:** Python code that registers spokes when imported, entry
points alone, a section of `pyproject.toml`.

**Reasons:**

- Readable without importing the package: this makes the inventory possible
- Discovery can report a broken spoke instead of crashing on it
- The file sits inside the package: it travels with the wheel and survives an
  editable install
- Entry points have no room for a priority or a `raw` flag. PySpokes uses them
  only to let a package
  [announce where its file is](declaring-spokes.md#declaring-the-package-through-an-entry-point)

**Trade-offs:**

- ❌ A dependency on PyYAML
- ❌ Build backends may leave the file out of the wheel unless told to include
  it

---

### Why discovery is automatic

**Alternative:** explicit registration only.

**Reasons:**

- Registration only would move the list of implementations back into the
  application
- That coupling is what the library exists to remove
- Explicit registration stays available through `register_spoke`

---

### Why one instance per spoke

**Alternatives:** a new instance per request, configurable scopes.

**Reasons:**

- Most spokes are services: a client, a gateway, a formatter
- One shared instance is what such code expects, and the cheapest to reason
  about
- Scopes need to know what a "request" is, which ties a library to a web
  framework

**When one shared instance is wrong:**

- The application asks for the class with `raw=True`
- Or the provider declares the spoke `raw: true`

---

### Why priorities

**Alternative:** first found wins.

**Reasons:**

- "First found" depends on installation order, which differs between a laptop
  and a container
- A number in the provider's own file is the same everywhere
- A package can override another without uninstalling it

**Trade-offs:**

- ❌ Priorities are a shared number line with no owner
- ❌ Two providers that both choose `10` are back to discovery order

---

### Why names

**Alternative:** one interface per variant.

**Reasons:**

- Several implementations of one interface can coexist
- The choice between them is made by configuration
- No new type for each variant

**Trade-offs:**

- ❌ Names are plain strings: a misspelled name finds nothing
- ✅ `spokes_by_name` turns that into a readable error

---

### Why errors keep their built-in base

- Every error derives from `PySpokesError`: code can catch the library's
  errors specifically
- Each also inherits from `ValueError` or `RuntimeError`: code that already
  catches the built-in ones keeps working

---

### Why the command line is an extra

- The library is imported by every application that uses it
- The command line is used by developers and CI only
- Typer and Rich stay in the `cli` extra: the runtime dependency is PyYAML
  alone

---

### Why configuration is read on first use

- Environment variables are read when the hub first does something, not when
  `pyspokes` is imported
- A program or a test can set them from Python, as long as it does so before
  the first request

## Architecture decisions

The short version. [Internals](internals.md) has the details.

### Discovery

```
First get_spoke() call
    ↓
Pass 1: distributions with a `pyspokes` entry point (metadata only)
    ↓
Pass 2: every other installed distribution (probe for spokes.yaml)
    ↓
Apply PYSPOKES_ONLY_PACKAGES
    ↓
Parse each spokes.yaml
    ↓
Import the module of each valid entry
    ↓
Keep one binding per spoke
```

**Key insight:** scanning is the expensive part, so it runs once.

- Nothing is scanned at import time
- A process that calls `disable_discovery()` and only uses `register_spoke`
  never scans
- A failed scan is remembered: every later request raises the same error
  rather than retrying against a half-read environment

### Resolution

```
get_spoke(Type, name=None)
    ↓
Filter bindings by type (exact or subclass)
    ↓
Filter by name (if given)
    ↓
Sort by priority (highest first)
    ↓
Call the winner (built once, then cached)
    ↓
Return
```

**Key insight:** type → name → priority, always in that order.

- Bindings live in a flat list, with no index keyed by type
- At the number of spokes a real application has, a linear pass is cheaper
  than keeping an index up to date

### Caching

**Cached:**

- The scan result (one binding per spoke)
- The instance built for each spoke
- A failed scan

**Not cached:**

- `raw` spokes: the application builds its own instances

### Cost

- **First request:** one pass over the installed distributions, plus the
  import of every module that holds a spoke
- **Later requests:** a filter and a sort over the bindings
- **Logging at `INFO`:** an extra stack walk per request to find the caller

## Influences

- **Python entry points:** packages advertise what they provide through their
  own metadata. PySpokes adds resolution by type, priorities, names and
  tooling on top (see
  [Compared to entry points alone](internals.md#compared-to-entry-points-alone))
- **The hub-and-spoke model:** the application is the hub, and every
  implementation it can plug in is a spoke

## What is left out

Deliberate omissions:

- Constructor injection
- Scopes
- Version negotiation
- Sandboxing
- Hot reloading

[Internals](internals.md#what-pyspokes-does-not-do) gives the reason for each
one, and lists
[the cases where another tool fits better](internals.md#when-to-use-it).
