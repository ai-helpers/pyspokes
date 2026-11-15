"""Log what each spoke injection returned and where it was requested from."""

from __future__ import annotations

import inspect
import logging
from inspect import FrameInfo
from typing import TYPE_CHECKING, Any

from .._constants import LOGGER_NAME

if TYPE_CHECKING:
    from ..bindings import SpokeBinding

logger = logging.getLogger(LOGGER_NAME)


def caller_frame() -> FrameInfo | None:
    """Capture the frame of the code requesting an injection, only when it will be logged.

    Must be called directly from the public ``get_spoke`` / ``get_spokes`` methods.
    Walking the stack with source context is expensive, so this is skipped
    entirely unless INFO logging is enabled.
    """
    if not logger.isEnabledFor(logging.INFO):
        return None
    # [0] is this helper, [1] is get_spoke/get_spokes, [2] is the caller
    return inspect.getouterframes(inspect.currentframe(), 1)[2]


def log_resolution(type_: type, value: Any, spoke: SpokeBinding | None, frame: FrameInfo | None, default: bool = False) -> None:
    """Log the injection report."""
    if logger.isEnabledFor(logging.INFO):
        logger.info("Spoke resolution")
        logger.info(f"  requested: {type_}")
        logger.info(f"  returned: {value} ({type(value)})")
        logger.info(f"  source: {spoke.def_} in {spoke.module}" if spoke is not None and not default else "  source: default value")
        if frame is not None:
            column = frame.positions.col_offset if frame.positions is not None else None
            logger.info(f"  called from: {frame.filename}:{frame.lineno}:{column}")
            logger.info(f"  call: {frame.code_context}")
