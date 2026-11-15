"""Environment-based configuration helpers.

All pyspokes runtime configuration comes from ``PYSPOKES_*`` environment
variables. Values are read at call time so tests and applications can set
them before the hub is first used.
"""

import os

from ._constants import ENV_VARS_PREFIX

_TRUTHY = {"1", "true", "yes", "on"}


def _env_list(name: str) -> list[str]:
    """Return a comma-separated environment variable as a list of stripped values."""
    raw = os.getenv(f"{ENV_VARS_PREFIX}{name}", "")
    return [value.strip() for value in raw.split(",")] if raw else []


def only_packages() -> list[str]:
    """Return the modules allowed to provide spokes (empty means any)."""
    return _env_list("ONLY_PACKAGES")


def only_spokes() -> list[str]:
    """Return the ``module.path`` spokes allowed to load (empty means any)."""
    return _env_list("ONLY_SPOKES")


def resolution_tracking_enabled() -> bool:
    """Return whether spoke resolution tracking is enabled via the environment."""
    return os.getenv(f"{ENV_VARS_PREFIX}TRACK_RESOLUTIONS", "").strip().lower() in _TRUTHY
