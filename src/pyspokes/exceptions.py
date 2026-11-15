"""Exceptions raised by pyspokes.

Every exception derives from ``PySpokesError``. Each one also keeps the built-in base
(``ValueError`` or ``RuntimeError``) that callers may already be catching.
"""


class PySpokesError(Exception):
    """Base class for all pyspokes errors."""


class SpokeDefinitionError(PySpokesError, ValueError):
    """Raised when a spoke definition does not have the expected shape."""


class SpokeLoadError(PySpokesError, RuntimeError):
    """Raised when a configured spoke cannot be loaded."""


class SpokeNotFoundError(PySpokesError, ValueError):
    """Raised when a spoke requested with ``required=True`` is not available."""


class SpokeRawMismatchError(PySpokesError, ValueError):
    """Raised when ``raw=False`` is requested for a spoke declared as raw."""
