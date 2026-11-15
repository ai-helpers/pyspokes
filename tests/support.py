from unittest import mock
from unittest.mock import mock_open, patch

from pyspokes.hub import Hub
from pyspokes.inventory import ReportCollector

# FAKE_PACKAGE = "pyspokes.tests.fake_package"
FAKE_PACKAGE = "fake_package"


#  mock classes for testing purposes
class Codec:
    """Sample class for testing purposes."""

    pass


class JsonCodec(Codec):
    """Sample class for testing purposes."""

    pass


class YamlCodec(Codec):
    """Sample class for testing purposes."""

    pass


class TomlCodec(Codec):
    """Sample class for testing purposes."""

    pass


class FallbackCodec:
    """Sample class for testing purposes."""

    pass


def make_codec() -> Codec:
    """Sample method for testing purposes."""
    # even though this is returning a TomlCodec instance, the return type is Codec,
    # so event if asking for a TomlCodec instance, other spokes might take precedence
    # because, from the pyspokes point of view, the type of this method is Codec
    return TomlCodec()


def make_json_codec() -> JsonCodec:
    """Sample method for testing purposes."""
    return JsonCodec()


class FakePackage:
    """Used to simulate a python module."""

    JsonCodec = JsonCodec
    YamlCodec = YamlCodec
    TomlCodec = TomlCodec


# Need those function to be static methods as well for testing purposes
FakePackage.make_codec = staticmethod(make_codec)
FakePackage.make_json_codec = staticmethod(make_json_codec)


def fake_spoke_files(reporter: ReportCollector) -> list[tuple[str, str]]:
    """Return the sample spoke definition path for hub tests."""
    reporter.start_package(FAKE_PACKAGE)
    reporter.package_loaded(FAKE_PACKAGE)
    return [(f"{FAKE_PACKAGE}/spokes.yaml", FAKE_PACKAGE)]


def scanned_hub(definition: str, report: dict | None = None, hub: Hub | None = None) -> Hub:
    """Returns a hub with mocked spokes.yaml file and available python modules."""
    if hub is None:
        hub = Hub()

    with mock.patch("pyspokes.hub.find_spoke_files", new=fake_spoke_files):
        with patch("builtins.open", mock_open(read_data=definition)):
            with patch("importlib.import_module", lambda x: FakePackage()):
                # with patch("importlib.import_module", lambda x: module):
                hub.scan(report=report)
                return hub
