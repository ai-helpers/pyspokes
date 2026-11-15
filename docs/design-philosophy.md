# Design philosophy

This page explains why PySpokes works the way it does: the principles behind
it, the alternatives that were set aside, and what each choice costs. Knowing
the reasoning makes it easier to tell whether the library fits a problem, and
to predict how it behaves in a case the other pages do not cover.

For *how* the hub works, see [Internals](internals.md).

## Principles

### A small surface

Most applications need two functions: `get_spoke` and `get_spokes`. Providers
need one file. There is no container to configure, no decorators to apply, and
a provider's code does not import PySpokes at all.

The cost is reach. PySpokes does not wire constructors, manage lifetimes or
start and stop services. It answers one question, "which implementation of
this type is installed?", and leaves the rest to the application.

### The type is the contract

A request names a type, and a spoke matches if it is that type or a subclass.
There are no string keys to keep in sync between the provider and the
application: both import the same interface, and a rename is a refactoring the
tools already understand. The return value is typed too, so
`get_spoke(Greeter)` is inferred as `Greeter | None`.

The cost is that a factory function must annotate its return type for the hub
to know what it produces, and that structural typing is out: a spoke has to
inherit from the requested type, not merely look like it.

### Installing is configuring

A package that ships a `spokes.yaml` is picked up when it is installed. The
application does not register it, import it or list it anywhere. That is what
lets a team publish an implementation without a change to the application.

The cost is that discovery is implicit. What a program gets depends on its
environment, and the first request pays for a scan. Both have an answer:
`pyspokes-cli inventory` shows what the environment provides, and the
`PYSPOKES_ONLY_PACKAGES` and `PYSPOKES_ONLY_SPOKES` variables or
`disable_discovery()` narrow or switch off the scan.

### Selection is explicit

Discovery is automatic; the choice between candidates is not left to chance.
It follows one rule in one order: type, then name, then priority. Nothing
depends on installation order or import order, with one stated exception: two
candidates with the same priority keep the order in which they were found.
When the choice matters, the provider says so with a priority or a name.

Every choice can also be explained after the fact, through the `INFO` logs,
[resolution tracking](inspecting.md#resolution-tracking) and the `check`
command.

### Work is deferred

Importing `pyspokes` does nothing. The scan runs on the first request, and
only once. A class is instantiated the first time it is requested, not when it
is discovered.

Two things are not deferred, on purpose. The module that holds a spoke is
imported during the scan, so that a broken spoke is reported once, up front,
rather than at the moment it is needed. And a factory without a return
annotation is called during the scan, because that is the only way to learn
its type.

### One broken spoke does not break the rest

A malformed entry, or a spoke whose module fails to import, is skipped with a
warning. The rest of the file and the other packages still load. On the
application side, a request that finds nothing returns `None` unless the
caller asked for a `default` or set `required=True`.

The cost is that a problem can pass unnoticed: a skipped spoke is a warning in
a log, and the next candidate quietly takes its place. Use `required=True` for
what the application cannot do without, and run `pyspokes-cli check` in CI to
catch the rest before deployment.

## Decisions

### Why a YAML file

The alternatives were Python code that registers spokes when imported,
entry points alone, and a section of `pyproject.toml`.

A data file can be read without importing the package, which is what makes the
inventory possible and lets discovery report a broken spoke instead of
crashing on it. It sits inside the package, so it travels with the wheel and
is still there in an editable install. Entry points can advertise objects but
have no room for a priority or a `raw` flag; PySpokes uses them for one thing
only, letting a package [announce where its file is](declaring-spokes.md#declaring-the-package-through-an-entry-point).

The cost is a dependency on PyYAML, and a file that build backends may leave
out of the wheel unless told to include it.

### Why discovery is automatic

The alternative is explicit registration only, which PySpokes also supports
through `register_spoke`. Making it the only way would move the list of
implementations back into the application, which is the coupling the library
exists to remove.

### Why one instance per spoke

The alternatives were a new instance per request, or configurable scopes.

Most spokes are services: a client, a gateway, a formatter. One shared
instance is what such code expects, and it is the cheapest thing to reason
about. Scopes need to know what a "request" is, which ties a library to a web
framework.

When one shared instance is wrong, the application takes over construction: it
asks for the class with `raw=True`, or the provider declares the spoke
`raw: true`.

### Why priorities

The alternative was "first found wins". That makes the result depend on the
order in which packages are installed or listed, which differs between a
laptop and a container. A number in the provider's own file is the same
everywhere, and lets a package override another without uninstalling it.

The cost is that priorities are a shared number line with no owner. Two
providers that both choose `10` are back to discovery order.

### Why names

The alternative was one interface per variant. Names let several
implementations of the same interface coexist and be chosen by configuration,
without a new type for each. They are plain strings, so nothing checks them:
a misspelled name finds nothing. `spokes_by_name` exists to turn that into a
readable error.

### Why errors keep their built-in base

Every error derives from `PySpokesError`, and each also inherits from
`ValueError` or `RuntimeError`. Code can catch the library's errors
specifically, and code that already catches the built-in ones keeps working.

### Why the command line is an extra

The library is imported by every application that uses it; the command line is
used by developers and CI. Keeping Typer and Rich in the `cli` extra leaves
the runtime dependency at PyYAML alone.

### Why configuration is read on first use

The environment variables are read when the hub first does something, not when
`pyspokes` is imported. A program or a test can therefore set them from
Python, as long as it does so before the first request.

## What is left out

PySpokes has no constructor injection, no scopes, no version negotiation, no
sandboxing and no hot reloading. Each of these is a deliberate omission, and
[Internals](internals.md#what-pyspokes-does-not-do) gives the reason for each
one, together with [the cases where another tool fits better](internals.md#when-to-use-it).
