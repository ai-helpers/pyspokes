from __future__ import annotations

import inspect
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from .._constants import LOGGER_NAME

if TYPE_CHECKING:
    from ..bindings import SpokeBinding


logger = logging.getLogger(LOGGER_NAME)


@dataclass(frozen=True)
class Resolution:
    """One recorded answer to a request.

    :param spoke_class: The class of what was returned, or ``None`` if nothing was.
    :param name: The name the request asked for.
    :param used_default: Whether the request fell back on its default.
    """

    spoke_class: type | None
    name: str | None
    used_default: bool


class ResolutionTracker:
    """Track spoke resolutions between requested and returned classes."""

    def __init__(self, enabled: bool = False):
        """Create a resolution tracker."""
        self._enabled = enabled
        self._spoke_mapping: dict[type, list[Resolution]] = {}

    def enable(self) -> None:
        """Enable resolution tracking."""
        self._enabled = True

    @staticmethod
    def _class_for_resolution(value: Any, candidate: SpokeBinding | None = None) -> type | None:
        """Return the class represented by a resolved spoke value."""
        if value is None:
            return None
        if inspect.isclass(value):
            return value
        if inspect.isfunction(value) or inspect.ismethod(value):
            return candidate.type_ if candidate is not None and inspect.isclass(candidate.type_) else None
        return type(value)

    def record(
        self,
        t: type,
        values: list[Any],
        *,
        name: str | None,
        used_default: bool,
        candidates: list[SpokeBinding] | None = None,
    ) -> None:
        """Record the classes returned for one spoke request."""
        if not self._enabled:
            return

        try:
            resolutions = self._spoke_mapping.setdefault(t, [])
            for index, value in enumerate(values):
                candidate = candidates[index] if candidates is not None and index < len(candidates) else None
                resolution = Resolution(
                    spoke_class=self._class_for_resolution(value, candidate),
                    name=name,
                    used_default=used_default,
                )
                if resolution not in resolutions:
                    resolutions.append(resolution)
        except Exception:
            logger.exception("Failed to record spoke resolution for requested type %s.", t)

    def get_mapping(self) -> dict[type, list[Resolution]]:
        """Return a copy of the observed spoke resolutions."""
        return {requested_type: list(resolutions) for requested_type, resolutions in self._spoke_mapping.items()}
