import importlib.metadata
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from pyspokes.inventory import ReportCollector
from pyspokes.loading.discovery import _discover_declared_spoke_files, _discover_spoke_files


def make_distribution(root: Path, name: str = "example-distribution", files=()):
    """Create a minimal distribution object for discovery tests."""
    return SimpleNamespace(
        name=name,
        version="1.0",
        files=list(files),
        locate_file=lambda relative: root / relative,
    )


def make_entry_point(value: str, distribution=None, distribution_name: str = "example-distribution", name: str = "definitions"):
    """Create an entry point for a declared spoke location."""
    return SimpleNamespace(name=name, value=value, dist=distribution or SimpleNamespace(name=distribution_name))


def test_standard_lookup_is_used_without_declarations(clean_tmp_path):
    """Verify that undeclared ``standard_package`` uses ``standard_package/spokes.yaml``."""
    tmp_path = clean_tmp_path
    package_root = tmp_path / "standard_package"
    package_root.mkdir()
    (package_root / "spokes.yaml").touch()
    distribution = make_distribution(tmp_path, name="standard-package")

    with (
        mock.patch("pyspokes.loading.discovery.importlib.metadata.entry_points", return_value=[]),
        mock.patch("pyspokes.loading.discovery.importlib.metadata.distributions", return_value=[distribution]),
        mock.patch("pyspokes.loading.discovery._packages_by_distribution", return_value={}),
    ):
        results = _discover_spoke_files()

    assert results == [(str(package_root / "spokes.yaml"), "standard_package")]


def test_declared_locations_support_multiple_references(clean_tmp_path):
    """Verify that ``definitions = "first_package, second_package"`` resolves both roots."""
    tmp_path = clean_tmp_path
    first_root = tmp_path / "first_package"
    second_root = tmp_path / "second_package"
    first_root.mkdir()
    second_root.mkdir()
    (first_root / "spokes.yaml").touch()
    (second_root / "spokes.yaml").touch()
    distribution = make_distribution(
        tmp_path,
        files=[Path("first_package/spokes.yaml"), Path("second_package/spokes.yaml")],
    )
    entry_point = make_entry_point("first_package, second_package", distribution=distribution)

    with (
        mock.patch("pyspokes.loading.discovery.importlib.metadata.entry_points", return_value=[entry_point]),
    ):
        results, distributions = _discover_declared_spoke_files()

    assert results == [
        (str(first_root / "spokes.yaml"), "first_package"),
        (str(second_root / "spokes.yaml"), "second_package"),
    ]
    assert distributions == {"example_distribution"}


def test_declared_distribution_skips_standard_lookup(clean_tmp_path):
    """Verify that an unresolved declaration suppresses standard lookup for its distribution."""
    tmp_path = clean_tmp_path
    package_root = tmp_path / "example_distribution"
    package_root.mkdir()
    (package_root / "spokes.yaml").touch()
    distribution = make_distribution(tmp_path)
    entry_point = make_entry_point("custom_package", distribution=distribution)

    with (
        mock.patch("pyspokes.loading.discovery.importlib.metadata.entry_points", return_value=[entry_point]),
        mock.patch("pyspokes.loading.discovery.importlib.metadata.distributions", return_value=[distribution]),
        mock.patch("pyspokes.loading.discovery._packages_by_distribution", return_value={}),
    ):
        report = {}
        results = _discover_spoke_files(ReportCollector(report))

    assert results == []
    assert report["custom_package"]["loaded"] is False
    assert "distribution metadata" in report["custom_package"]["reason"]


def test_declared_package_requires_root_level_spokes_file(clean_tmp_path):
    """Verify that declaring ``package`` ignores ``package/nested/spokes.yaml``."""
    tmp_path = clean_tmp_path
    package_root = tmp_path / "package"
    nested_root = package_root / "nested"
    nested_root.mkdir(parents=True)
    (nested_root / "spokes.yaml").touch()
    distribution = make_distribution(tmp_path, files=[Path("package/nested/spokes.yaml")])
    entry_point = make_entry_point("package", distribution=distribution)

    with (
        mock.patch("pyspokes.loading.discovery.importlib.metadata.entry_points", return_value=[entry_point]),
    ):
        report = {}
        results, _ = _discover_declared_spoke_files(ReportCollector(report))

    assert results == []
    assert report["package"]["loaded"] is False
    assert "distribution metadata" in report["package"]["reason"]


def test_declared_discovery_does_not_import_packages(clean_tmp_path):
    """Verify that declared discovery uses distribution metadata without importing packages."""
    tmp_path = clean_tmp_path
    package_root = tmp_path / "package"
    package_root.mkdir()
    spokes_file = package_root / "spokes.yaml"
    spokes_file.touch()
    distribution = make_distribution(tmp_path, files=[Path("package/spokes.yaml")])
    entry_point = make_entry_point("package", distribution=distribution)

    with (
        mock.patch("pyspokes.loading.discovery.importlib.metadata.entry_points", return_value=[entry_point]),
        mock.patch("pyspokes.loading.discovery.importlib.import_module", side_effect=AssertionError("package imported")),
    ):
        results, _ = _discover_declared_spoke_files()

    assert results == [(str(spokes_file), "package")]


def test_distribution_name_mismatch_is_resolved(clean_tmp_path):
    """Verify that ``display-name`` resolves its installed ``actual_package`` root."""
    tmp_path = clean_tmp_path
    package_root = tmp_path / "actual_package"
    package_root.mkdir()
    (package_root / "spokes.yaml").touch()
    (tmp_path / "display_name-1.0.dist-info").mkdir()
    distribution = make_distribution(tmp_path, name="display-name")

    with (
        mock.patch("pyspokes.loading.discovery.importlib.metadata.entry_points", return_value=[]),
        mock.patch("pyspokes.loading.discovery.importlib.metadata.distributions", return_value=[distribution]),
        mock.patch(
            "pyspokes.loading.discovery._packages_by_distribution",
            return_value={"display_name": ["actual_package"]},
        ),
    ):
        report = {}
        results = _discover_spoke_files(ReportCollector(report))

    assert results == [(str(package_root / "spokes.yaml"), "actual_package")]
    assert "display_name" not in report
    assert report["actual_package"]["loaded"] is True


def test_distribution_name_mismatch_without_spokes_file_is_reported(clean_tmp_path):
    """Verify that a mapped package without spokes.yaml is reported as not loaded."""
    tmp_path = clean_tmp_path
    package_root = tmp_path / "actual_package"
    package_root.mkdir()
    (tmp_path / "display_name-1.0.dist-info").mkdir()
    distribution = make_distribution(tmp_path, name="display-name")

    with (
        mock.patch("pyspokes.loading.discovery.importlib.metadata.entry_points", return_value=[]),
        mock.patch("pyspokes.loading.discovery.importlib.metadata.distributions", return_value=[distribution]),
        mock.patch(
            "pyspokes.loading.discovery._packages_by_distribution",
            return_value={"display_name": ["actual_package"]},
        ),
    ):
        report = {}
        results = _discover_spoke_files(ReportCollector(report))

    assert results == []
    assert report["display_name"] == {
        "path": str(package_root),
        "loaded": False,
        "reason": "The package has no spokes.yaml file.",
    }


def test_record_fallback_accepts_only_package_root(clean_tmp_path):
    """Verify that RECORD entry ``record_package/spokes.yaml`` is accepted."""
    tmp_path = clean_tmp_path
    package_root = tmp_path / "record_package"
    package_root.mkdir()
    (package_root / "spokes.yaml").touch()
    dist_info = tmp_path / "record-package-1.0.dist-info"
    dist_info.mkdir()
    recorded_file = Path("record_package/spokes.yaml")
    distribution = make_distribution(tmp_path, name="record-package", files=[recorded_file])

    with (
        mock.patch("pyspokes.loading.discovery.importlib.metadata.entry_points", return_value=[]),
        mock.patch("pyspokes.loading.discovery.importlib.metadata.distributions", return_value=[distribution]),
        mock.patch("pyspokes.loading.discovery._packages_by_distribution", return_value={}),
    ):
        report = {}
        results = _discover_spoke_files(ReportCollector(report))

    assert results == [(str(package_root / "spokes.yaml"), "record_package")]
    assert "record-package" not in report
    assert report["record_package"]["loaded"] is True


def test_record_fallback_rejects_nested_spokes_file(clean_tmp_path):
    """Verify that RECORD entry ``record_package/nested/spokes.yaml`` is ignored."""
    tmp_path = clean_tmp_path
    package_root = tmp_path / "record_package"
    (package_root / "nested").mkdir(parents=True)
    (package_root / "nested" / "spokes.yaml").touch()
    dist_info = tmp_path / "record-package-1.0.dist-info"
    dist_info.mkdir()
    distribution = make_distribution(
        tmp_path,
        name="record-package",
        files=[Path("record_package/nested/spokes.yaml")],
    )

    with (
        mock.patch("pyspokes.loading.discovery.importlib.metadata.entry_points", return_value=[]),
        mock.patch("pyspokes.loading.discovery.importlib.metadata.distributions", return_value=[distribution]),
        mock.patch("pyspokes.loading.discovery._packages_by_distribution", return_value={}),
    ):
        results = _discover_spoke_files()

    assert results == []


def test_record_fallback_handles_dotted_distribution_name(clean_tmp_path):
    """Verify that dotted distribution names resolve their normalized metadata directory."""
    tmp_path = clean_tmp_path
    package_root = tmp_path / "boolean"
    package_root.mkdir()
    (package_root / "spokes.yaml").touch()
    (tmp_path / "boolean_py-1.0.dist-info").mkdir()
    distribution = make_distribution(
        tmp_path,
        name="boolean.py",
        files=[Path("boolean/spokes.yaml")],
    )

    with (
        mock.patch("pyspokes.loading.discovery.importlib.metadata.entry_points", return_value=[]),
        mock.patch("pyspokes.loading.discovery.importlib.metadata.distributions", return_value=[distribution]),
        mock.patch("pyspokes.loading.discovery._packages_by_distribution", return_value={}),
    ):
        results = _discover_spoke_files()

    assert results == [(str(package_root / "spokes.yaml"), "boolean")]


def test_non_normalized_metadata_directory_is_found(clean_tmp_path, caplog):
    """Verify that ``ruamel.yaml-0.17.40.dist-info`` (dotted, not normalized) is located without a warning."""
    tmp_path = clean_tmp_path
    package_root = tmp_path / "ruamel"
    package_root.mkdir()
    (package_root / "spokes.yaml").touch()
    dist_info = tmp_path / "ruamel.yaml-0.17.40.dist-info"
    dist_info.mkdir()
    (dist_info / "METADATA").write_text("Metadata-Version: 2.1\nName: ruamel.yaml\nVersion: 0.17.40\n")
    (dist_info / "RECORD").write_text("ruamel/spokes.yaml,,\n")
    distribution = importlib.metadata.PathDistribution(dist_info)

    with (
        mock.patch("pyspokes.loading.discovery.importlib.metadata.entry_points", return_value=[]),
        mock.patch("pyspokes.loading.discovery.importlib.metadata.distributions", return_value=[distribution]),
        mock.patch("pyspokes.loading.discovery._packages_by_distribution", return_value={}),
        caplog.at_level("WARNING", logger="pyspokes"),
    ):
        results = _discover_spoke_files()

    assert results == [(str(package_root / "spokes.yaml"), "ruamel")]
    assert "Cannot locate the package" not in caplog.text
