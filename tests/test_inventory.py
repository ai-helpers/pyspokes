from unittest import mock
from unittest.mock import mock_open, patch

from pyspokes._constants import ENV_VARS_PREFIX
from pyspokes.hub import Hub
from pyspokes.inventory import ReportCollector
from tests.support import FAKE_PACKAGE, fake_spoke_files, scanned_hub


def test_report_collector_is_not_created_when_report_is_not_requested():
    """Keep report collection off the normal parsing path."""
    with (
        mock.patch("pyspokes.hub.find_spoke_files", return_value=[]),
        mock.patch("pyspokes.hub.ReportCollector") as report_collector,
    ):
        Hub().scan()

    report_collector.assert_not_called()


def test_package_not_loaded():
    """Verify that a package with no usable definitions is marked as not loaded."""
    """Test that the report shows package not loaded when no definitions are provided."""
    report: dict = {}
    Hub().scan(report)
    assert report["pyspokes"]["loaded"] is False


def test_package_loaded():
    """Verify that a package with a valid definitions file is marked as loaded."""
    """Test that the report shows package loaded when definitions are provided."""
    definition = """
    - path: JsonCodec
      raw: True
      priority: 2
    """
    report: dict = {}
    scanned_hub(definition, report)
    assert report[FAKE_PACKAGE]["loaded"] is True


def test_spoke_valid():
    """Verify that a valid spoke definition receives a successful report entry."""
    """Test that the report shows spoke valid when definition is provided."""
    definition = """
    - path: JsonCodec
      raw: True
      priority: 2
    """
    report: dict = {}
    scanned_hub(definition, report)
    assert report[FAKE_PACKAGE]["spokes"]["JsonCodec"]["valid"] is True


def test_spoke_report_uses_default_priority_for_invalid_priority():
    """Verify that the report shows the effective default priority."""
    definition = """
    - path: JsonCodec
      priority: not-an-integer
    """
    report: dict = {}
    scanned_hub(definition, report=report)

    spoke_definition = report[FAKE_PACKAGE]["spokes"]["JsonCodec"]["def"]
    assert spoke_definition["priority"] == "not-an-integer"
    assert spoke_definition["effective_priority"] == 1


def test_spoke_with_invalid_raw_value_is_reported_as_not_loaded(caplog):
    """Verify that invalid spoke definitions are included as not loaded."""
    definition = """
    - path: JsonCodec
      raw: not-a-boolean
    """
    report: dict = {}
    with caplog.at_level("WARNING", logger="pyspokes"):
        scanned_hub(definition, report=report)

    spoke_report = report[FAKE_PACKAGE]["spokes"]["JsonCodec"]
    assert spoke_report["loaded"] is False
    assert spoke_report["reason"]
    assert "'raw' must be true or false" in caplog.text


def test_spoke_invalid(caplog):
    """Verify that an import failure warns and marks the affected spoke definition as invalid."""
    """Test that the report shows spoke invalid when definition is incorrect."""
    definition = """
    - path: wrong_path.JsonCodec
      raw: True
      priority: 2
    """
    report: dict = {}
    with mock.patch("pyspokes.hub.find_spoke_files", new=fake_spoke_files):
        with patch("builtins.open", mock_open(read_data=definition)):
            with patch("importlib.import_module", lambda x: {}):
                with caplog.at_level("WARNING", logger="pyspokes"):
                    Hub().scan(report=report)
                assert "Skipping spoke wrong_path.JsonCodec" in caplog.text
                assert report[FAKE_PACKAGE]["spokes"]["wrong_path.JsonCodec"]["valid"] is False
                assert report[FAKE_PACKAGE]["spokes"]["wrong_path.JsonCodec"]["reason"] is not None


def test_module_not_allowed():
    """Verify that modules excluded by configuration are marked as ignored."""
    with mock.patch.dict("os.environ", {f"{ENV_VARS_PREFIX}ONLY_PACKAGES": f"not_{FAKE_PACKAGE}"}, clear=True):
        report = {}

        def patched_find_spoke_files(reporter: ReportCollector):
            reporter.start_package(FAKE_PACKAGE)
            from pathlib import Path

            return [(str(Path(FAKE_PACKAGE) / "spokes.yaml"), FAKE_PACKAGE)]

        with mock.patch("pyspokes.loading.discovery._discover_spoke_files", patched_find_spoke_files):
            Hub().scan(report=report)
        assert report[FAKE_PACKAGE]["loaded"] is False
        assert "reason" in report[FAKE_PACKAGE]


def test_spoke_not_allowed():
    """Verify that spokes excluded by configuration are marked as invalid."""
    with mock.patch.dict("os.environ", {f"{ENV_VARS_PREFIX}ONLY_SPOKES": f"{FAKE_PACKAGE}.JsonCodec,{FAKE_PACKAGE}.make_codec"}, clear=True):
        definition = """
        - path: JsonCodec
          priority: 2

        - path: YamlCodec
          priority: 2

        - path: make_codec
          priority: 1

        - path: make_json_codec
          priority: 1
        """
        report = {}
        scanned_hub(definition, report=report)
        # allowed spokes
        assert report[FAKE_PACKAGE]["spokes"]["JsonCodec"]["valid"] is True
        assert report[FAKE_PACKAGE]["spokes"]["make_codec"]["valid"] is True

        ## not allowed spokes
        assert report[FAKE_PACKAGE]["spokes"]["YamlCodec"]["valid"] is False
        assert "reason" in report[FAKE_PACKAGE]["spokes"]["YamlCodec"]
        assert report[FAKE_PACKAGE]["spokes"]["make_json_codec"]["valid"] is False
        assert "reason" in report[FAKE_PACKAGE]["spokes"]["make_json_codec"]


def log_report(report: dict):
    """Helper function to log the report for debugging."""
    import json

    print(json.dumps(report, indent=2))
