# API reference

Everything below is importable from `pyspokes`.

## Module-level functions

These are the methods of a shared [`Hub`](#pyspokes.Hub) instance, exported as
`pyspokes.hub`. They take the arguments documented on the class.

| Function            | Hub method                                    | Purpose                                           |
|---------------------|-----------------------------------------------|---------------------------------------------------|
| `get_spoke`         | {py:meth}`~pyspokes.Hub.get_spoke`            | The best spoke for a type.                        |
| `get_spokes`        | {py:meth}`~pyspokes.Hub.get_spokes`           | Every spoke for a type, by descending priority.   |
| `register_spoke`    | {py:meth}`~pyspokes.Hub.register_spoke`       | Add a spoke from code.                            |
| `disable_discovery` | {py:meth}`~pyspokes.Hub.disable_discovery`    | Do not scan installed packages.                   |
| `spokes_by_name`    | {py:meth}`~pyspokes.Hub.spokes_by_name`       | The candidates for a type, grouped by name.       |
| `track_resolutions` | {py:meth}`~pyspokes.Hub.track_resolutions`    | Start recording resolutions.                      |
| `get_resolutions`   | {py:meth}`~pyspokes.Hub.get_resolutions`      | What has been resolved so far.                    |

## Hub

```{eval-rst}
.. autoclass:: pyspokes.Hub
   :members: get_spoke, get_spokes, register_spoke, disable_discovery, spokes_by_name, track_resolutions, get_resolutions, scan
```

## Constants

`pyspokes.UNNAMED`
: Pass as `name` to select only the spokes declared without a name.

`pyspokes.LOGGER_NAME`
: The name of the logger PySpokes writes to (`"pyspokes"`).

## Data types

```{eval-rst}
.. autoclass:: pyspokes.SpokeDef
   :members:

.. autoclass:: pyspokes.SpokeBinding
   :members: get, matches

.. autoclass:: pyspokes.Resolution
   :members:
```

## Exceptions

Every exception derives from `PySpokesError`, and also from the built-in
exception shown, so existing `except ValueError` handlers keep working.

| Exception               | Also a         | Raised when                                                  |
|-------------------------|----------------|--------------------------------------------------------------|
| `PySpokesError`         | `Exception`    | Base class; never raised directly.                           |
| `SpokeNotFoundError`    | `ValueError`   | `get_spoke(..., required=True)` finds nothing.               |
| `SpokeRawMismatchError` | `ValueError`   | `raw=False` is requested for a spoke declared `raw: true`.   |
| `SpokeDefinitionError`  | `ValueError`   | A `spokes.yaml` entry is malformed (caught during discovery). |
| `SpokeLoadError`        | `RuntimeError` | A spoke's target cannot be imported or called.               |

During discovery, `SpokeDefinitionError` and `SpokeLoadError` are caught,
logged as warnings and recorded in the inventory; they do not stop the scan.
`register_spoke` lets `SpokeLoadError` propagate.
