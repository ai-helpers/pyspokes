"""Spoke hub: holds the discovered spokes and resolves them by type."""

import copy
import logging
from collections.abc import Callable
from datetime import datetime
from typing import Any, TypeVar

from . import config
from ._constants import LOGGER_NAME
from .bindings import SpokeBinding, SpokeDef
from .exceptions import SpokeLoadError, SpokeNotFoundError, SpokeRawMismatchError
from .inventory import NULL_REPORT_COLLECTOR, ReportCollector
from .loading.definitions import iter_spoke_definitions
from .loading.discovery import find_spoke_files
from .resolution.log import caller_frame, log_resolution
from .resolution.tracker import Resolution, ResolutionTracker

UNNAMED: str = "UNNAMED"

logger = logging.getLogger(LOGGER_NAME)


T = TypeVar("T")


class Hub:
    """The place where spokes are registered and looked up by type.

    A hub scans the installed packages for ``spokes.yaml`` files the first time it is asked
    for a spoke, and only once. Spokes added with :meth:`register_spoke` live next to the
    discovered ones.
    """

    def __init__(self) -> None:
        """Create an empty hub; installed packages are scanned on first use."""
        self._scanned = False
        self._scan_error: Exception | None = None

        # storing a dict with all the different combinations upfront doesn't seem to be worth it,
        # so we store the list of spokes and filter them on demand.
        # Results are cached in their corresponding SpokeBinding object.
        self._bindings: list[SpokeBinding] = []
        self._resolution_tracker = ResolutionTracker()

        self._only_spokes: list[str] | None = None
        self._matched_allowed: set[str] = set()

    def _load_config(self) -> None:
        """Read the environment configuration the first time the hub is used, not when it is created."""
        if self._only_spokes is not None:
            return
        self._only_spokes = config.only_spokes()
        if config.resolution_tracking_enabled():
            self._resolution_tracker.enable()

    def scan(self, report: dict | None = None) -> None:
        """Discover the spokes of every installed package and register them.

        Called automatically by the first lookup. Calling it again does nothing.

        :param report: A dictionary to fill with the inventory of packages and spokes found.
        """
        start = datetime.now()
        self._load_config()

        if self._scanned:
            return

        if self._scan_error is not None:
            raise self._scan_error

        existing_stubs = self._bindings.copy()
        reporter = ReportCollector(report) if report is not None else NULL_REPORT_COLLECTOR
        try:
            candidates = find_spoke_files(reporter)
            for module, spokes_file, p_def in iter_spoke_definitions(candidates, reporter):
                try:
                    self._register_spoke(spoke_def=p_def, module=module, reporter=reporter)
                except SpokeLoadError as error:
                    reporter.spoke_invalid(module, p_def.path, str(error))
                    logger.warning(
                        "Skipping spoke %s of package %s (%s): %s",
                        p_def.path,
                        module,
                        spokes_file,
                        error,
                    )
                    continue

                if self._only_spokes and self._matched_allowed >= set(self._only_spokes) and not reporter.enabled:
                    # no need to continue unless report is requested, in which case we continue to complete the report
                    break
        except Exception as error:
            self._bindings = existing_stubs
            self._scan_error = error
            raise

        self._scanned = True
        if logger.isEnabledFor(logging.INFO):
            spoke_list = "\n  ".join(f"{p.type_} from {p.def_} in {p.module}" for p in self._bindings)
            logger.info("Registered spokes:\n  %s", str(spoke_list))
            logger.info(f"Spoke scan completed in {datetime.now() - start}")

    def _register_spoke(
        self,
        spoke_def: SpokeDef,
        module: str,
        reporter: ReportCollector = NULL_REPORT_COLLECTOR,
        class_or_method: type | Callable | None = None,
    ) -> None:
        self._load_config()
        key = f"{module}.{spoke_def.path}"
        if not self._only_spokes or key in self._only_spokes:
            reporter.spoke_valid(module, spoke_def.path)
            p: SpokeBinding = SpokeBinding(
                spoke_def,
                module=module,
                class_or_method=class_or_method,
            )
            if p.type_ is not None:
                self._bindings.append(p)
                if self._only_spokes:
                    self._matched_allowed.add(key)
            else:
                logger.error(f"Skipping spoke {spoke_def}: its type could not be determined.")

        else:
            reporter.spoke_invalid(module, spoke_def.path, "Not listed in PYSPOKES_ONLY_SPOKES.")

    def find_candidates(self, /, t: type[T], *, name: str | None = None) -> list[SpokeBinding]:
        """Return the bindings that can answer a request, highest priority first.

        :param t: The requested type. A spoke matches if its type is ``t`` or a subclass of it.
        :param name: Keep only the spokes with this name. ``UNNAMED`` keeps the spokes declared
            without a name; ``None`` keeps them all.
        """
        self.scan()

        candidates: list[SpokeBinding] = [p for p in self._bindings if p.matches(t)]

        if name == UNNAMED:  # if name is UNNAMED, only return those with no name defined
            candidates = [p for p in candidates if p.def_.name is None]
        elif name is not None:  # filter by name if provided
            candidates = [p for p in candidates if p.def_.name == name]

        # sort the candidates by priority
        candidates.sort(key=lambda x: x.def_.priority, reverse=True)

        return candidates

    def get_spoke(
        self,
        /,
        t: type[T],
        *,
        name: str | None = None,
        default: Callable[[], T | None] = lambda: None,
        required: bool = False,
        raw: bool | None = None,
    ) -> T | None:
        """Return the highest-priority spoke for a type.

        :param t: The requested type. A spoke matches if its type is ``t`` or a subclass of it.
        :param name: Keep only the spokes with this name. ``UNNAMED`` keeps the spokes declared
            without a name; ``None`` keeps them all.
        :param default: Called to produce the result when no spoke matches.
        :param required: Raise instead of using ``default`` when no spoke matches.
        :param raw: ``True`` returns the class or function itself instead of calling it.
            ``False`` insists on an instance and raises if the spoke is declared raw.
            ``None`` follows the spoke's own declaration.
        :raises SpokeNotFoundError: ``required`` is set and no spoke matches.
        :raises SpokeRawMismatchError: ``raw`` is ``False`` and the spoke is declared raw.
        """
        frame = caller_frame()

        candidates: list[SpokeBinding] = self.find_candidates(t, name=name)

        if len(candidates) > 0:
            candidate = candidates[0]

            res = self._get_values_from_candidates([candidate], name=name, raw=raw, type_=t)

            log_resolution(t, res[0], candidate, frame)
            self._resolution_tracker.record(
                t,
                [res[0]],
                name=name,
                used_default=False,
                candidates=[candidate],
            )

            return res[0]

        if required:
            raise SpokeNotFoundError(f"No spoke found for required type {t}{' named ' + repr(name) if name else ''}.")

        default_res = default()
        log_resolution(t, default_res, None, frame, default=True)
        self._resolution_tracker.record(
            t,
            [default_res],
            name=name,
            used_default=True,
        )
        return default_res

    @staticmethod
    def _get_values_from_candidates(candidates: list[SpokeBinding], raw: bool | None, type_: type[T], name: str | None) -> Any:
        values = []
        for candidate in candidates:
            if raw is False and candidate.def_.raw:
                raise SpokeRawMismatchError(
                    f"The spoke for type {type_}{' named ' + repr(name) if name else ''} is declared raw, "
                    f"so it cannot be requested with raw=False."
                )

            values.append(candidate.class_or_method if raw else candidate.get())

        return values

    def get_spokes(
        self, /, t: type[T], *, name: str | None = None, default: Callable[[], list[T] | None] = lambda: None, raw: bool | None = None
    ) -> list[T] | None:
        """Return every spoke for a type, highest priority first.

        :param t: The requested type. A spoke matches if its type is ``t`` or a subclass of it.
        :param name: Keep only the spokes with this name. ``UNNAMED`` keeps the spokes declared
            without a name; ``None`` keeps them all.
        :param default: Called to produce the result when no spoke matches. Without it the
            result is ``None``, not an empty list.
        :param raw: ``True`` returns the classes or functions themselves instead of calling them.
            ``False`` insists on instances and raises if any spoke is declared raw.
            ``None`` follows each spoke's own declaration.
        :raises SpokeRawMismatchError: ``raw`` is ``False`` and a matching spoke is declared raw.
        """
        frame = caller_frame()

        candidates: list[SpokeBinding] = self.find_candidates(t, name=name)

        if len(candidates) > 0:
            logger.debug("candidates: %s", str(candidates))
            values = Hub._get_values_from_candidates(candidates, raw, t, name)
            self._resolution_tracker.record(
                t,
                values,
                name=name,
                used_default=False,
                candidates=candidates,
            )
            return values

        default_res = default()
        log_resolution(t, default_res, None, frame, default=True)
        values = default_res if isinstance(default_res, list) else [default_res]
        self._resolution_tracker.record(
            t,
            values,
            name=name,
            used_default=True,
        )
        return default_res

    def get_resolutions(self) -> dict[type, list[Resolution]]:
        """Return what has been resolved so far, keyed by requested type.

        Empty unless tracking was turned on with :meth:`track_resolutions` or the
        ``PYSPOKES_TRACK_RESOLUTIONS`` environment variable.
        """
        return self._resolution_tracker.get_mapping()

    def track_resolutions(self) -> None:
        """Start recording which spoke answers each request."""
        self._resolution_tracker.enable()

    def spokes_by_name(self, /, t: type[T]) -> dict[str | None, list[SpokeBinding]]:
        """Group the candidates for a type by name.

        :param t: The requested type.
        :return: Copies of the matching bindings, keyed by spoke name (``None`` for unnamed
            spokes), each list sorted by descending priority. Empty if nothing matches.
        """
        candidates: list[SpokeBinding] = self.find_candidates(t)

        candidates_by_name: dict = {}
        for c in candidates:
            if c.def_.name not in candidates_by_name.keys():
                candidates_by_name[c.def_.name] = [copy.deepcopy(c)]
            else:
                candidates_by_name[c.def_.name].append(copy.deepcopy(c))

        return candidates_by_name

    def register_spoke(self, class_or_method: type | Callable, name: str | None = None, priority: int = 1, raw: bool = False) -> None:
        """Register a class or a factory function as a spoke.

        :param class_or_method: The class to instantiate, or the function to call, when the
            spoke is requested. A function should annotate its return type.
        :param name: A label requests can filter on.
        :param priority: Higher wins when several spokes match the same request.
        :param raw: Hand out ``class_or_method`` itself instead of calling it.
        :raises SpokeLoadError: The target cannot be imported or called.
        """
        module, *submodules = class_or_method.__module__.split(".", maxsplit=1)
        path = (submodules[0] if submodules else "") + "." + class_or_method.__qualname__
        spoke_def = SpokeDef(path=path, name=name, priority=priority, raw=raw)
        # For __main__ or builtins module, or locally-defined classes, pass the direct reference to avoid import issues
        # builtins can occur when classes are defined in code executed via exec()
        # <locals> appears in qualname for classes defined within functions
        needs_direct_ref = module in ("__main__", "builtins") or "<locals>" in class_or_method.__qualname__
        self._register_spoke(spoke_def, module, class_or_method=class_or_method if needs_direct_ref else None)

    def disable_discovery(self) -> None:
        """Do not scan installed packages; only spokes added with :meth:`register_spoke` are used.

        Has no effect, apart from a warning, once the hub has already scanned.
        """
        if self._scan_error is not None:
            raise self._scan_error
        if self._scanned:
            logger.warning("disable_discovery() was called after the spoke scan already ran; it has no effect.")
        else:
            self._scanned = True


hub = Hub()

get_spoke = hub.get_spoke
get_spokes = hub.get_spokes
spokes_by_name = hub.spokes_by_name
get_resolutions = hub.get_resolutions
track_resolutions = hub.track_resolutions
register_spoke = hub.register_spoke
disable_discovery = hub.disable_discovery
