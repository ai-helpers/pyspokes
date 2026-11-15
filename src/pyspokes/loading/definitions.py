"""Load and validate spoke definitions from ``spokes.yaml`` files."""

import dataclasses
import logging
from collections.abc import Iterator, Mapping
from typing import Any

from yaml import safe_load

from .._constants import LOGGER_NAME
from ..bindings import SpokeDef
from ..exceptions import SpokeDefinitionError
from ..inventory import NULL_REPORT_COLLECTOR, ReportCollector

logger = logging.getLogger(LOGGER_NAME)

_FIELDS = tuple(field.name for field in dataclasses.fields(SpokeDef))


def validate_spoke_definition(spoke_def: Any, module: str, spokes_file: str, index: int) -> SpokeDef:
    """Validate and construct a spoke definition from YAML data."""
    context = f"{spokes_file}: entry {index} of package {module} is invalid"
    if not isinstance(spoke_def, Mapping):
        raise SpokeDefinitionError(f"{context}: it must be a mapping.")

    unknown = sorted(str(key) for key in spoke_def if key not in _FIELDS)
    if unknown:
        raise SpokeDefinitionError(
            f"{context}: unknown field{'s' if len(unknown) > 1 else ''} {', '.join(map(repr, unknown))}. "
            f"Allowed fields are {', '.join(map(repr, _FIELDS))}."
        )

    path = spoke_def.get("path")
    if not isinstance(path, str) or not path.strip():
        raise SpokeDefinitionError(f"{context}: 'path' must be a non-empty string.")

    priority = spoke_def.get("priority", 1)
    if isinstance(priority, bool) or not isinstance(priority, int):
        logger.warning("%s: 'priority' must be an integer; falling back to 1.", context)
        priority = 1

    raw = spoke_def.get("raw", False)
    if not isinstance(raw, bool):
        raise SpokeDefinitionError(f"{context}: 'raw' must be true or false.")

    return SpokeDef(**{**spoke_def, "priority": priority})


def _read_definitions(spokes_file: str, module: str) -> list | None:
    """Read a ``spokes.yaml`` file and return its list of raw definitions, or None on error."""
    try:
        with open(spokes_file) as file:
            spoke_defs = safe_load(file)
    except Exception as error:
        logger.error(f"Cannot read {spokes_file} (package {module}): {type(error).__name__}: {error}")
        return None
    if spoke_defs is None:
        spoke_defs = []
    if not isinstance(spoke_defs, list):
        logger.error(f"{spokes_file} (package {module}) must contain a YAML list of spoke definitions.")
        return None
    return spoke_defs


def iter_spoke_definitions(
    candidates: list[tuple[str, str]],
    reporter: ReportCollector = NULL_REPORT_COLLECTOR,
) -> Iterator[tuple[str, str, SpokeDef]]:
    """Yield ``(module, spokes_file, definition)`` for every valid spoke definition.

    Invalid definitions are logged, reported, and skipped.
    """
    for spokes_file, module in candidates:
        spoke_defs = _read_definitions(spokes_file, module)
        if spoke_defs is None:
            continue
        if spoke_defs:
            reporter.start_spokes(module)
        for index, spoke_def in enumerate(spoke_defs):
            try:
                p_def = validate_spoke_definition(spoke_def, module, spokes_file, index)
            except SpokeDefinitionError as error:
                logger.warning(str(error))
                reporter.spoke_definition_invalid(module, index, spoke_def, str(error))
                continue
            reporter.spoke_definition(module, p_def.path, spoke_def, p_def.priority)
            yield module, spokes_file, p_def
