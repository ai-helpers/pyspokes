# Internals

This page explains what the hub does behind `get_spoke`, what it deliberately
does not do, and when another tool is a better fit.

## How discovery works

The hub scans the environment once, on the first request. Nothing is scanned
at import time, and a process that only uses `register_spoke` after
`disable_discovery()` never scans at all.

A scan produces a list of `spokes.yaml` files, each tied to an import package.
The hub looks in two passes.

**1. Declared packages.** Distributions that expose a `pyspokes` entry point
named `definitions` are handled from metadata alone. The hub checks that the
distribution's file list contains `<package>/spokes.yaml` and takes it. These
distributions are not inspected again in the second pass.

**2. Every other installed distribution.** For each one, the hub tries in
order and stops at the first that yields a package directory:

1. A directory named after the distribution, next to its metadata. This is
   the ordinary `site-packages` layout.
2. The import packages the distribution is recorded as providing. This covers
   distributions whose import name differs from their distribution name.
3. The source tree behind an editable install, read from `direct_url.json`.
   Both `<root>/src/<package>` and `<root>/<package>` are tried. Only
   `file://` sources are supported.
4. The distribution's `RECORD`, searched for a top-level `<package>/spokes.yaml`.

Whichever pass finds a file, `PYSPOKES_ONLY_PACKAGES` is applied to the
result.

Each file is then parsed. Every valid entry becomes a *binding*: the
declaration plus the imported class or function and the type it answers to.
Importing happens here, during the scan, so a spoke whose module fails to
import is reported once, up front, instead of at the moment it is requested.

## How a request is answered

The hub keeps bindings in a flat list. A request filters that list by type,
then by name, sorts what is left by priority, and calls the winner. There is
no index keyed by type: with the number of spokes a real application has, a
linear pass is cheaper than keeping one up to date, and results are cached on
the binding once built.

A failed scan is remembered. If discovery itself raises, every later request
raises the same error rather than retrying against a half-read environment.

## What it costs

- **First request:** one pass over the installed distributions, plus the
  import of every module that holds a spoke. Declaring an entry point removes
  the per-distribution probing for that package; `PYSPOKES_ONLY_SPOKES` can end
  the pass early.
- **Later requests:** a filter and a sort over the bindings.
- **Logging at `INFO`:** an extra stack walk per request to find the caller.

`scripts/run_perf.py` in the repository measures discovery time for the
working tree against another git ref.

## What PySpokes does not do

- **No constructor injection.** The hub calls classes and factories with no
  arguments. It does not read constructor signatures or build dependency
  graphs. A spoke that needs collaborators asks the hub for them itself, or is
  declared `raw` and built by the application.
- **No scopes.** There is one instance per spoke per hub. No per-request or
  per-thread lifetimes.
- **No version negotiation.** If two packages provide the same interface, both
  are candidates; compatibility between them is a packaging concern.
- **No isolation.** Spokes run in the application's process with its
  privileges. Installing a package that ships a `spokes.yaml` is enough for its
  code to be imported, so treat the set of installed packages as trusted.
  `PYSPOKES_ONLY_PACKAGES` narrows that set.
- **No hot reloading.** The environment is read once.

## When to use it

PySpokes fits when the *set of implementations is decided by what is
installed*: an application with optional integrations, a platform that teams
extend with their own packages, a library with swappable backends.

It is the wrong tool when:

- there is one implementation and no plan for a second. Import it.
- the choice is made per call from data. A dictionary of callables is simpler.
- you need a full dependency-injection container with scopes and wiring.
- plugins come from untrusted parties and must be sandboxed.

## Compared to entry points alone

Python's entry points already let a package advertise objects. PySpokes adds
three things on top: resolution by *type* rather than by a string key,
priorities and names to choose between competing implementations, and tooling
to explain the choice. If you only need "give me everything registered under
this group", `importlib.metadata.entry_points` is enough.
