"""Core spoke definitions and runtime wrappers."""

import importlib
import inspect
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from ._constants import LOGGER_NAME
from .exceptions import SpokeLoadError

logger = logging.getLogger(LOGGER_NAME)


@dataclass
class SpokeDef:
    """One spoke declaration, as written in ``spokes.yaml`` or passed to ``register_spoke``.

    :param path: Location of the class or function, relative to its package.
    :param name: A label requests can filter on.
    :param priority: Higher wins when several spokes match the same request.
    :param raw: Hand out the class or function itself instead of calling it.
    """

    path: str
    name: str | None = None
    priority: int = 1
    raw: bool = False


T = TypeVar("T")


class SpokeBinding(Generic[T]):  # noqa: UP046 - preserve the public generic's runtime behavior
    """A declaration bound to the class or function it points to.

    :ivar def_: The declaration.
    :ivar module: The package that provides the spoke.
    :ivar class_or_method: The imported class or function.
    :ivar type_: The type the spoke answers to.
    """

    def __init__(self, spoke_def: SpokeDef, module: str, class_or_method: type | Callable | None = None):
        """
        Create a SpokeBinding instance.

        :param spoke_def: The spoke definition
        :param module:  The name of the module where the spoke is defined
        :param class_or_method: Optional direct reference to the class or method (for __main__ module)
        """
        self._obj: Any = None
        self.type_: type[T] | None = None
        self.class_or_method: Callable[..., Any]
        self.def_: SpokeDef = spoke_def
        self.module = module

        names = spoke_def.path.rsplit(".", 1)
        module = module + ("." + names[0] if len(names) > 1 else "")

        try:
            start = time.time()
            if class_or_method is not None:
                self.class_or_method = class_or_method
                logger.debug(f"registering {class_or_method} by direct reference")
            else:
                self.class_or_method = getattr(importlib.import_module(module), names[-1])
                logger.debug(f"imported {module} in {time.time() - start:.3f}s")
            self.type_ = SpokeBinding.get_type(self.class_or_method)
            obj = None
            if not self.type_:
                obj = self.class_or_method()

            if obj is not None:
                self._obj = obj
                self.type_ = SpokeBinding.get_type(type(obj))
                logger.warning(
                    "%s has no return annotation, so it was called at registration time to find its type. "
                    "Annotate its return type to defer the call until the spoke is requested.",
                    self.class_or_method,
                )

            logger.debug(f"resolved spoke target {self.class_or_method}")
        except Exception as error:
            raise SpokeLoadError(f"Cannot import {names[-1]} from {module}: {type(error).__name__}: {error}") from error

    def get(self, singleton: bool = True) -> Any:
        """Return the spoke's value, building it on first use; a generator yields its next item."""
        result: Any = None
        if singleton and self._obj is not None:
            result = self._obj

        if result is None:
            result = self.class_or_method if self.def_.raw else self.class_or_method()

        if singleton:
            self._obj = result

        if inspect.isgenerator(result):
            return next(result)

        return result

    def matches(self, target_type: type) -> bool:
        """Return whether this spoke can answer a request for ``target_type``."""
        if self.type_ == target_type:
            return True
        # Special case: if target_type is 'type', match any class
        if target_type is type and inspect.isclass(self.type_):
            return True
        try:
            spoke_type = SpokeBinding.get_type(self.class_or_method)
            if spoke_type and inspect.isclass(spoke_type) and inspect.isclass(target_type):
                return issubclass(spoke_type, target_type)
        except TypeError:
            # issubclass raises TypeError for non-class types
            pass
        return False

    @staticmethod
    def get_type(spoke):
        """Return the type represented by a spoke class, function, or instance."""
        if inspect.isclass(spoke):
            return spoke
        if inspect.isfunction(spoke) or inspect.ismethod(spoke):
            signature = inspect.signature(spoke)
            return None if signature.return_annotation is inspect.Signature.empty else signature.return_annotation
        return type(spoke)

    def __str__(self):
        """Return the spoke metadata as a formatted string."""
        return (
            f"Module: {self.module}\n"
            f"Class or Method: {self.class_or_method}\n"
            f"Type: {self.type_}\n"
            f"Object: {self._obj}\n"
            f"SpokeBinding Definition:\n"
            f"  Name: {self.def_.name}\n"
            f"  Path: {self.def_.path}\n"
            f"  Priority: {self.def_.priority}\n"
            f"  Raw: {self.def_.raw}\n"
        )

    def __repr__(self):
        """Return the official string representation."""
        return self.__str__()
