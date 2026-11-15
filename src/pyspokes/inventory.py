"""Build spoke discovery reports."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any


class ReportCollector:
    """Own the structure and mutation of a spoke discovery report."""

    def __init__(self, report: dict | None):
        """Collect report data in the supplied dictionary."""
        self._report = report

    @property
    def enabled(self) -> bool:
        """Return whether report data is being collected."""
        return self._report is not None

    def start_package(self, package_name: str) -> None:
        """Start reporting discovery for a package."""
        if self._report is None:
            return
        self._report[package_name] = {}

    def rename_package(self, old_name: str, new_name: str) -> None:
        """Move a report entry to its resolved import package name."""
        if self._report is None:
            return
        if old_name != new_name:
            self._report[new_name] = self._report.pop(old_name)

    def set_package_path(self, package_name: str, path: Path) -> None:
        """Record the path inspected for a package."""
        if self._report is None:
            return
        self._report[package_name]["path"] = str(path)

    def set_resolved_path(self, package_name: str, path: Path) -> None:
        """Record the resolved spoke package path."""
        if self._report is None:
            return
        self._report[package_name]["resolved_path"] = str(path)

    def package_loaded(self, package_name: str) -> None:
        """Mark a package as loaded."""
        if self._report is None:
            return
        self._report[package_name]["loaded"] = True

    def package_not_loaded(self, package_name: str, reason: str) -> None:
        """Mark a package as not loaded and record the reason."""
        if self._report is None:
            return
        self._report[package_name]["loaded"] = False
        self._report[package_name]["reason"] = reason

    def declared_package_loaded(self, package_name: str, path: Path) -> None:
        """Record a successfully resolved declared package."""
        if self._report is None:
            return
        self._report[package_name] = {
            "path": str(path),
            "resolved_path": str(path),
            "loaded": True,
        }

    def declared_package_not_loaded(self, package_name: str) -> None:
        """Record a declared package that could not be resolved."""
        if self._report is None:
            return
        self._report[package_name] = {
            "loaded": False,
            "reason": "Declared by an entry point, but its spokes.yaml is not listed in the distribution metadata.",
        }

    def package_not_allowed(self, package_name: str) -> None:
        """Record a package excluded by the allowed-modules configuration."""
        if self._report is None:
            return
        if package_name not in self._report:
            self._report[package_name] = {}
        self.package_not_loaded(package_name, "Not listed in PYSPOKES_ONLY_PACKAGES.")

    def start_spokes(self, package_name: str) -> None:
        """Start reporting spoke definitions for a package."""
        if self._report is None:
            return
        self._report[package_name]["spokes"] = {}

    def spoke_definition_invalid(
        self,
        package_name: str,
        index: int,
        definition: Any,
        reason: str,
    ) -> None:
        """Record a malformed spoke definition."""
        if self._report is None:
            return
        path = definition.get("path", f"<definition {index}>") if isinstance(definition, Mapping) else f"<definition {index}>"
        self._report[package_name]["spokes"][path] = {
            "def": definition,
            "loaded": False,
            "valid": False,
            "reason": reason,
        }

    def spoke_definition(
        self,
        package_name: str,
        path: str,
        definition: Mapping,
        effective_priority: int,
    ) -> None:
        """Record a validated spoke definition."""
        if self._report is None:
            return
        report_definition = dict(definition)
        if report_definition.get("priority", 1) != effective_priority:
            report_definition["effective_priority"] = effective_priority
        self._report[package_name]["spokes"][path] = {"def": report_definition}

    def spoke_valid(self, package_name: str, path: str) -> None:
        """Mark a spoke definition as valid."""
        if self._report is None:
            return
        self._report[package_name]["spokes"][path]["valid"] = True

    def spoke_invalid(self, package_name: str, path: str, reason: str) -> None:
        """Mark a spoke definition as invalid."""
        if self._report is None:
            return
        spoke_report = self._report[package_name]["spokes"][path]
        spoke_report["valid"] = False
        spoke_report["reason"] = reason


NULL_REPORT_COLLECTOR = ReportCollector(None)
