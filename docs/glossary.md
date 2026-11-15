# Glossary

The terms used across this documentation, in alphabetical order.

## Binding

A [definition](#definition) joined to the class or function it points to and
to the [type](#spoke-type) it answers to. The hub keeps one binding per
registered spoke. In code: `SpokeBinding`. Applications see bindings through
[`spokes_by_name`](resolving-spokes.md#seeing-every-candidate).

## Candidate

A spoke that matches a request by type and, if one was given, by name. When
there are several, [priority](#priority) decides.

## Core package

A package that owns an [interface](#interface) and provides no spokes. The
application and the [providers](#provider-package) both depend on it, and not
on each other. A convention used in this documentation, not something the
library enforces.

## Declared package

A package that announces its `spokes.yaml` through a `pyspokes` entry point,
so the hub finds it from metadata without inspecting the distribution. See
[Declaring the package through an entry point](declaring-spokes.md#declaring-the-package-through-an-entry-point).

## Default

A callable passed as `default=` to `get_spoke` or `get_spokes`. It is called
to produce the result when no spoke matches, and not otherwise.

## Definition

One entry of a `spokes.yaml` file, or the equivalent arguments of
`register_spoke`: a [path](#path) and optional [name](#name),
[priority](#priority) and [raw](#raw) fields. In code: `SpokeDef`.

## Discovery

Finding the `spokes.yaml` files of the installed packages and registering
what they declare. It runs once per hub, on the first request. Also called
the *scan*. See [How discovery works](internals.md#how-discovery-works).

## Distribution

What `pip` installs: a named, versioned unit such as `greet-english`. It can
differ from the [import package](#import-package) it contains.

## Factory

A function declared as a spoke. The hub calls it with no arguments and hands
out what it returns. Its return annotation is its [spoke type](#spoke-type).

## Generator spoke

A spoke whose target returns a generator. Each request advances the generator
by one step and returns the yielded value, so repeated requests give
different results.

## Hub

The object that holds the registered spokes and answers requests. The
module-level functions belong to one shared hub, `pyspokes.hub`; an
application or a test can create its own with `Hub()`.

## Import package

The name used in an `import` statement, such as `greet_english`. Spoke
[paths](#path), `PYSPOKES_ONLY_PACKAGES` and the keys of the
[inventory](#inventory) all use import package names.

## Interface

The type an application asks for, usually an abstract base class. Any class
can play the role: a spoke matches if it is the requested type or a subclass
of it.

## Inventory

The report of every package the hub looked at and every spoke it found, with
the reason for anything that was not loaded. Printed by the `inventory`
command. See [Inventory: what is installed](inspecting.md#inventory-what-is-installed).

## Name

An optional label on a spoke. A request can filter on it with `name=`.
Several spokes can share a name.

## Path

Where a spoke's class or function lives, relative to the package that
declares it: `greeters.CasualGreeter` in `greet_english/spokes.yaml` is
`CasualGreeter` in `greet_english.greeters`.

## Priority

An integer on a spoke, `1` by default. Candidates are sorted from highest to
lowest; `get_spoke` returns the first.

## Provider package

A package that implements an [interface](#interface) and declares the
implementations in a `spokes.yaml`.

## Raw

Handing out the class or function itself instead of calling it. A provider
asks for it with `raw: true` in the definition; an application asks for it
with `raw=True` in the request. See
[Instances or raw targets](resolving-spokes.md#instances-or-raw-targets).

## Registration

Adding a spoke to a hub. Discovery registers what `spokes.yaml` files
declare; `register_spoke` registers a class or function directly from code.

## Request

A call to `get_spoke` or `get_spokes`: a type, and optionally a name.

## Required

A request made with `required=True`. It raises `SpokeNotFoundError` instead
of returning `None` or the default when nothing matches.

## Resolution

Answering a request: filter the registered spokes by type, then by name, sort
by priority, and return the first or all of them. See
[How a request is matched](resolving-spokes.md#how-a-request-is-matched).

## Resolution tracking

An opt-in record of which spoke answered each request, read back with
`get_resolutions`. See [Resolution tracking](inspecting.md#resolution-tracking).

## Shared instance

The object the hub builds the first time a spoke is requested and returns on
every later request. Does not apply to [raw](#raw) requests or
[generator spokes](#generator-spoke).

## Spoke

A class or function that the hub can hand out when an application asks for a
type. Declared in a `spokes.yaml` or added with `register_spoke`.

## Spoke id

The import package name followed by the spoke's path, such as
`greet_english.greeters.CasualGreeter`. Used by `PYSPOKES_ONLY_SPOKES`.

## Spoke type

The type a spoke answers to. For a class, the class itself. For a
[factory](#factory), its return annotation, whatever it actually builds.

## spokes.yaml

The YAML file at the root of an import package that lists its spokes. See
[Declaring spokes](declaring-spokes.md#the-spokesyaml-file).

## Unnamed

A spoke declared without a name. Leaving `name` out of a request matches
named and unnamed spokes alike; passing the `UNNAMED` constant matches only
the unnamed ones.
