"""Discover spoke definition files in installed distributions."""

import functools
import importlib.metadata
import itertools
import json
import logging
import time
from pathlib import Path

from .. import config
from .._constants import LOGGER_NAME
from ..inventory import NULL_REPORT_COLLECTOR, ReportCollector

logger = logging.getLogger(LOGGER_NAME)

SPOKES_FILENAME = "spokes.yaml"


@functools.lru_cache(maxsize=1)
def _packages_by_distribution() -> dict[str, list[str]]:
    """Return import package names indexed by normalized distribution name."""
    packages_by_distribution: dict[str, list[str]] = {}
    for package_name, distributions in importlib.metadata.packages_distributions().items():
        for distribution_name in distributions:
            key = distribution_name.replace("-", "_").lower()
            packages_by_distribution.setdefault(key, []).append(package_name)
    return packages_by_distribution


def _metadata_dir(dist, package_name: str) -> Path:
    """Return the distribution's metadata directory (``*.dist-info`` or ``*.egg-info``).

    The directory the distribution was actually loaded from is preferred, because installers
    do not agree on its spelling (``ruamel.yaml-0.17.40.dist-info`` vs ``ruamel_yaml-0.17.40.dist-info``).
    The normalized name is only a fallback for distribution objects that do not expose their path.
    """
    actual = getattr(dist, "_path", None)
    if isinstance(actual, Path) and actual.exists():
        return actual
    return Path(str(dist.locate_file(""))) / f"{package_name.replace('.', '_')}-{dist.version}.dist-info"


def _locate_adjacent_package_dir(dist, package_name: str, reporter: ReportCollector) -> Path | None:
    """Locate the package directory sitting next to the distribution metadata (standard layout)."""
    path: Path = Path(dist.locate_file("") / package_name)
    if path.exists():
        reporter.set_package_path(package_name, path)
        return path
    return None


def _locate_from_import_packages(
    dist,
    package_name: str,
    packages_by_distribution: dict[str, list[str]],
    reporter: ReportCollector,
) -> tuple[Path | None, str, bool]:
    """Locate the package via the distribution's recorded import packages.

    Handles distributions whose import name differs from the distribution name.
    Returns ``(found_path, package_name, package_root_found)``; ``package_name``
    is renamed to the import package when a ``spokes.yaml`` is found under it.
    """
    package_root_found = False
    package_root: Path | None = None
    for import_package_name in packages_by_distribution.get(package_name.lower(), []):
        package_path = Path(dist.locate_file("")) / import_package_name
        if package_path.is_dir():
            package_root_found = True
            package_root = package_root or package_path
        if (package_path / SPOKES_FILENAME).is_file():
            reporter.rename_package(package_name, import_package_name)
            return package_path, import_package_name, package_root_found

    if package_root is not None:
        reporter.set_package_path(package_name, package_root)
        reporter.package_not_loaded(package_name, f"The package has no {SPOKES_FILENAME} file.")
    return None, package_name, package_root_found


def _resolve_editable_install(dist_info_path: Path, package_name: str, reporter: ReportCollector) -> Path | None:
    """Resolve an editable install's source tree through its ``direct_url.json``."""
    direct_url = dist_info_path / "direct_url.json"
    if not direct_url.is_file():
        return None

    with open(direct_url) as file:
        data = json.load(file)
    source = data.get("url", "")

    reporter.set_package_path(package_name, dist_info_path)

    if not source.startswith("file://"):
        reporter.package_not_loaded(
            package_name,
            f"The editable install points to {source}; only file:// sources are supported.",
        )
        return None

    found = Path(source[7:])
    if (found / "src" / package_name).exists():
        found = Path(found / "src" / package_name)
    elif (found / package_name).exists():
        found = Path(found / package_name)
    reporter.set_resolved_path(package_name, found)
    return found


def _locate_from_record(dist, dist_info_path: Path, package_name: str, reporter: ReportCollector) -> tuple[Path | None, str]:
    """Locate a ``spokes.yaml`` through the distribution's RECORD file.

    This is the final fallback when ``direct_url.json`` did not resolve an
    editable package. Returns ``(found_path, package_name)``.
    """
    reporter.set_package_path(package_name, dist_info_path)
    for recorded_file in dist.files or ():
        recorded_path = str(recorded_file).replace("\\", "/")
        parts = recorded_path.split("/")
        if len(parts) != 2 or parts[-1] != SPOKES_FILENAME:
            continue
        import_package_name = parts[0]
        if import_package_name.endswith((".dist-info", ".egg-info", ".data")):
            continue
        candidate = Path(dist.locate_file(recorded_file))
        if candidate.is_file():
            reporter.rename_package(package_name, import_package_name)
            return candidate.parent, import_package_name
    return None, package_name


def _discover_spoke_files(reporter: ReportCollector = NULL_REPORT_COLLECTOR) -> list[tuple[str, str]]:
    """Return spoke definition files and their corresponding package names."""
    results = []
    declared_results, declared_distributions = _discover_declared_spoke_files(reporter)
    results.extend(declared_results)
    packages_by_distribution = _packages_by_distribution()
    for dist in list(importlib.metadata.distributions()):
        package_name = dist.name.replace("-", "_")
        if package_name.lower() in declared_distributions:
            continue
        reporter.start_package(package_name)

        found = _locate_adjacent_package_dir(dist, package_name, reporter)
        if found is None:
            dist_info_path = _metadata_dir(dist, package_name)
            if not dist_info_path.exists():
                reporter.package_not_loaded(package_name, f"Cannot locate the package: {str(dist_info_path)} does not exist.")
                logger.warning("Cannot locate the package: %s does not exist.", str(dist_info_path))
                continue

            found, package_name, package_root_found = _locate_from_import_packages(dist, package_name, packages_by_distribution, reporter)
            if found is None and not package_root_found:
                found = _resolve_editable_install(dist_info_path, package_name, reporter)
            if found is None and not package_root_found:
                found, package_name = _locate_from_record(dist, dist_info_path, package_name, reporter)

        if found:
            spokes_file = found / SPOKES_FILENAME
            if spokes_file.is_file():
                results.append((str(spokes_file), package_name))
                reporter.package_loaded(package_name)
            else:
                reporter.package_not_loaded(package_name, f"The package has no {SPOKES_FILENAME} file.")

    return results


def _discover_declared_spoke_files(
    reporter: ReportCollector = NULL_REPORT_COLLECTOR,
) -> tuple[list[tuple[str, str]], set[str]]:
    """Find declared spoke definitions using distribution metadata only."""
    results: list[tuple[str, str]] = []
    declared_distributions: set[str] = set()
    only_packages = config.only_packages()

    entry_points_start = time.perf_counter()
    entry_points = importlib.metadata.entry_points(group="pyspokes")
    logger.debug(
        "Loading pyspokes entry points took %.3f ms",
        (time.perf_counter() - entry_points_start) * 1000,
    )
    for entry_point in entry_points:
        if entry_point.name != "definitions":
            continue

        if entry_point.dist is not None and entry_point.dist.name:
            declared_distributions.add(entry_point.dist.name.replace("-", "_").lower())

        for reference in entry_point.value.split(","):
            package_name = reference.strip()
            if not package_name:
                continue

            if only_packages and package_name not in only_packages:
                logger.warning("Skipping %s: not listed in PYSPOKES_ONLY_PACKAGES.", package_name)
                reporter.package_not_allowed(package_name)
                continue

            distribution = entry_point.dist
            if distribution is None or not distribution.files:
                logger.warning("An entry point declares %s, but its spokes.yaml is not listed in the distribution metadata", package_name)
                reporter.declared_package_not_loaded(package_name)
                continue

            package_path = Path(package_name.replace(".", "/")) / SPOKES_FILENAME
            recorded_file = next((file for file in distribution.files if Path(file) == package_path), None)
            if recorded_file is None:
                logger.warning(
                    "An entry point declares %s, but its spokes.yaml is not listed in the distribution metadata",
                    package_name,
                )
                reporter.declared_package_not_loaded(package_name)
                continue

            spokes_file = Path(str(distribution.locate_file(recorded_file)))
            if spokes_file.is_file():
                results.append((str(spokes_file), package_name))
                reporter.declared_package_loaded(package_name, spokes_file.parent)
            else:
                logger.warning(
                    "No %s found at the root of declared package %s",
                    SPOKES_FILENAME,
                    package_name,
                )

    return results, declared_distributions


def find_spoke_files(reporter: ReportCollector = NULL_REPORT_COLLECTOR) -> list[tuple[str, str]]:
    """Return discovered spoke definition files filtered by configuration."""
    candidates = _discover_spoke_files(reporter)

    only_packages = config.only_packages()
    logger.debug(f"Allowed modules: {only_packages if only_packages else 'any'}")

    if only_packages:
        for candidate in candidates[:]:
            if candidate[1] not in only_packages:
                logger.warning(f"Skipping {candidate[1]}: not listed in PYSPOKES_ONLY_PACKAGES.")
                reporter.package_not_allowed(candidate[1])
                candidates.remove(candidate)

    candidates.sort(key=lambda item: item[1])
    return [next(module) for _, module in itertools.groupby(candidates, lambda item: item[1])]
