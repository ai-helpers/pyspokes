from unittest import mock

import pytest

from pyspokes._constants import ENV_VARS_PREFIX
from pyspokes.exceptions import PySpokesError, SpokeNotFoundError, SpokeRawMismatchError
from pyspokes.hub import UNNAMED, Hub
from pyspokes.loading.discovery import find_spoke_files
from tests.support import (
    FAKE_PACKAGE,
    Codec,
    FallbackCodec,
    JsonCodec,
    TomlCodec,
    YamlCodec,
    make_codec,
    scanned_hub,
)

# from fake_package import (
#     YamlCodec,
#     JsonCodec,
#     FallbackCodec,
#     Codec,
#     TomlCodec,
# )


def test_empty_spoke_file_is_ignored(clean_tmp_path):
    """Verify that an empty ``spokes.yaml`` (equivalent to no YAML entries) is ignored."""
    tmp_path = clean_tmp_path
    spokes_file = tmp_path / "spokes.yaml"
    spokes_file.touch()
    hub = Hub()

    with mock.patch("pyspokes.hub.find_spoke_files", return_value=[(str(spokes_file), "empty_package")]):
        hub.scan()

    assert hub._bindings == []


@pytest.mark.parametrize(
    "definition",
    [
        "- path: JsonCodec\n  raw: 'false'",
        "- path: ''",
        "- JsonCodec",
    ],
)
def test_invalid_spoke_definition_is_skipped(definition):
    """Skip malformed spoke definitions without blocking the scan."""
    hub = scanned_hub(definition)
    assert hub._scanned is True
    assert hub._bindings == []


def test_unknown_field_is_reported_by_name(caplog):
    """Name the unknown field and the allowed ones instead of surfacing a raw TypeError."""
    with caplog.at_level("WARNING", logger="pyspokes"):
        hub = scanned_hub("- path: JsonCodec\n  colour: red\n  size: 3")

    assert hub._bindings == []
    assert "unknown fields 'colour', 'size'" in caplog.text
    assert "Allowed fields are 'path', 'name', 'priority', 'raw'" in caplog.text
    assert "__init__" not in caplog.text


def test_invalid_priority_uses_default_and_warns(caplog):
    """Use the default priority when a spoke priority is invalid."""
    hub = scanned_hub("- path: JsonCodec\n  priority: high")

    assert hub._bindings[0].def_.priority == 1
    assert "'priority' must be an integer" in caplog.text


def test_invalid_spoke_definition_does_not_block_valid_spokes():
    """Continue loading valid definitions after a malformed definition."""
    definition = """
    - path: JsonCodec
      raw: invalid

    - path: YamlCodec
    """
    hub = scanned_hub(definition)
    assert len(hub._bindings) == 1
    assert isinstance(hub.get_spoke(Codec), YamlCodec)


def test_failed_parse_is_not_retried():
    """Preserve the original scan failure for subsequent lookups."""
    hub = Hub()
    with mock.patch("pyspokes.hub.find_spoke_files", side_effect=RuntimeError("discovery failed")) as get_candidates:
        with pytest.raises(RuntimeError, match="discovery failed") as first_error:
            hub.scan()
        with pytest.raises(RuntimeError, match="discovery failed") as second_error:
            hub.scan()

    assert first_error.value is second_error.value
    assert get_candidates.call_count == 1


def test_by_type():
    """Test injection by type."""
    def_file = """
    - path: JsonCodec
      name: 'summarization'

    - path: YamlCodec
      priority: 2
        """
    hub: Hub = scanned_hub(def_file)
    assert isinstance(hub.get_spoke(YamlCodec), YamlCodec)


def test_default_value():
    """Test injection with default value."""
    def_file = """
    - path: JsonCodec
    """
    hub: Hub = scanned_hub(def_file)
    assert isinstance(hub.get_spoke(TomlCodec, default=FallbackCodec), FallbackCodec)


def test_spoke_mapping_records_requested_name_and_returned_class():
    """Record the requested base class, name, and returned spoke class."""
    hub: Hub = scanned_hub("- path: JsonCodec\n  name: summarization")
    hub.track_resolutions()

    assert isinstance(hub.get_spoke(Codec, name="summarization", default=FallbackCodec), JsonCodec)

    resolution = hub.get_resolutions()[Codec][0]
    assert resolution.spoke_class is JsonCodec
    assert resolution.name == "summarization"
    assert resolution.used_default is False


def test_spoke_mapping_is_opt_in():
    """Do not record resolutions until tracking is enabled."""
    hub: Hub = scanned_hub("- path: JsonCodec")

    hub.get_spoke(Codec)

    assert hub.get_resolutions() == {}


def test_spoke_mapping_can_be_enabled_with_environment_variable():
    """Enable resolution tracking from the environment."""
    with mock.patch.dict("os.environ", {f"{ENV_VARS_PREFIX}TRACK_RESOLUTIONS": "true"}, clear=True):
        hub: Hub = scanned_hub("- path: JsonCodec")

    hub.get_spoke(Codec)

    assert hub.get_resolutions()[Codec][0].spoke_class is JsonCodec


def test_spoke_mapping_does_not_duplicate_repeated_resolution():
    """Do not duplicate the same resolution when it is requested repeatedly."""
    hub: Hub = scanned_hub("- path: JsonCodec\n  name: summarization")
    hub.track_resolutions()

    hub.get_spoke(Codec, name="summarization")
    hub.get_spoke(Codec, name="summarization")

    assert len(hub.get_resolutions()[Codec]) == 1


def test_spoke_mapping_failure_does_not_break_spoke_resolution():
    """Ignore mapping failures after the spoke has been resolved."""
    hub: Hub = scanned_hub("- path: JsonCodec")
    hub.track_resolutions()

    with mock.patch.object(hub._resolution_tracker, "_class_for_resolution", side_effect=RuntimeError("mapping failed")):
        result = hub.get_spoke(Codec)

    assert isinstance(result, JsonCodec)


def test_spoke_mapping_records_default_resolution():
    """Record when a requested default supplies the returned class."""
    hub = Hub()
    hub.track_resolutions()
    assert isinstance(hub.get_spoke(Codec, default=FallbackCodec), FallbackCodec)

    resolution = hub.get_resolutions()[Codec][0]
    assert resolution.spoke_class is FallbackCodec
    assert resolution.name is None
    assert resolution.used_default is True


def test_higher_priority():
    """Test injection with higher priority."""
    def_file = """
    - path: JsonCodec
      priority: 1

    - path: YamlCodec
      priority: 2
    """
    hub: Hub = scanned_hub(def_file)
    assert isinstance(hub.get_spoke(Codec), YamlCodec)


def test_name_filter():
    """Test injection with name filter."""
    def_file = """
    - path: JsonCodec
      name: 'summarization'

    - path: YamlCodec
    """
    hub: Hub = scanned_hub(def_file)
    print("test_name_filter", hub.get_spoke(Codec, name="summarization"), JsonCodec)
    assert isinstance(hub.get_spoke(Codec, name="summarization"), JsonCodec)


def test_name_filter_over_priority():
    """Test that name filter takes precedence over priority."""
    def_file = """
    - path: JsonCodec
      name: 'summarization'
      priority: 1

    - path: YamlCodec
      priority: 2
    """
    hub: Hub = scanned_hub(def_file)
    assert isinstance(hub.get_spoke(Codec, name="summarization"), JsonCodec)


def test_name_filter_with_any():
    """Test that name filter with no name returns all objects sorted by priority."""
    def_file = """
    - path: JsonCodec
      name: 'summarization'
      priority: 3

    - path: YamlCodec
      priority: 1

    - path: TomlCodec
      priority: 2
    """
    hub: Hub = scanned_hub(def_file)
    inject_objects = hub.get_spokes(Codec)
    assert len(inject_objects) == 3
    assert isinstance(inject_objects[0], JsonCodec)
    assert isinstance(inject_objects[1], TomlCodec)
    assert isinstance(inject_objects[2], YamlCodec)


def test_name_filter_with_unnamed():
    """Test that name filter with None returns unnamed objects sorted by priority."""
    def_file = """
    - path: JsonCodec
      name: 'summarization'
      priority: 3

    - path: YamlCodec
      priority: 1

    - path: TomlCodec
      priority: 2
    """
    hub: Hub = scanned_hub(def_file)
    inject_objects = hub.get_spokes(Codec, name=UNNAMED)
    assert len(inject_objects) == 2
    assert isinstance(inject_objects[0], TomlCodec)
    assert isinstance(inject_objects[1], YamlCodec)


def test_name_filter_with_name():
    """Test that name filter with a name returns properly named objects sorted by priority."""
    def_file = """
    - path: JsonCodec
      name: 'summarization'
      priority: 3

    - path: YamlCodec
      name: 'summarization'
      priority: 2

    - path: TomlCodec
      priority: 1
    """
    hub: Hub = scanned_hub(def_file)
    inject_objects = hub.get_spokes(Codec, name="summarization")
    assert len(inject_objects) == 2
    assert isinstance(inject_objects[0], JsonCodec)
    assert isinstance(inject_objects[1], YamlCodec)


def test_name_filter_with_non_existing_name():
    """Test that name filter with a name returns None if name is not found."""
    def_file = """
    - path: JsonCodec
      name: 'summarization'
      priority: 3

    - path: YamlCodec
      priority: 1

    - path: TomlCodec
      priority: 2
    """
    hub: Hub = scanned_hub(def_file)
    inject_objects = hub.get_spokes(Codec, name="paketito")
    assert inject_objects is None


def test_get_spoke_stubs_dict():
    """Test the spokes_by_name method."""
    def_file = """
    - path: JsonCodec
      name: 'child-class'
      priority: 3

    - path: YamlCodec
      name: 'child-class'
      priority: 2

    - path: JsonCodec
      name: 'some-name'
      priority: 1

    - path: YamlCodec
      name: 'some-name'
      priority: 2

    - path: JsonCodec
      priority: 1

    - path: YamlCodec
      priority: 2
    """
    hub: Hub = scanned_hub(def_file)
    inject_objects = hub.spokes_by_name(Codec)
    print(inject_objects)
    assert "child-class" in inject_objects.keys()
    assert isinstance(inject_objects["child-class"][0].get(), JsonCodec)
    assert isinstance(inject_objects["child-class"][1].get(), YamlCodec)
    assert "some-name" in inject_objects.keys()
    assert isinstance(inject_objects["some-name"][0].get(), YamlCodec)
    assert isinstance(inject_objects["some-name"][1].get(), JsonCodec)
    assert None in inject_objects.keys()
    assert isinstance(inject_objects[None][0].get(), YamlCodec)
    assert isinstance(inject_objects[None][1].get(), JsonCodec)


def test_name_filter_with_different_priorities():
    """Test that in case of multiple candidates with same name, the one with higher priority is selected."""
    def_file = """
    - path: JsonCodec
      name: 'summarization'
      priority: 1

    - path: YamlCodec
      name: 'summarization'
      priority: 2
    """
    hub: Hub = scanned_hub(def_file)
    assert isinstance(hub.get_spoke(Codec, name="summarization"), YamlCodec)


def test_by_none_existing_name():
    """Test candidates with name defined but not matching requested name are discarded."""
    def_file = """
    - path: JsonCodec
      name: 'summarization'
      priority: 3

    - path: YamlCodec
      priority: 1

    - path: TomlCodec
      priority: 2
    """
    hub: Hub = scanned_hub(def_file)
    assert hub.get_spoke(Codec, name="paketito") is None


def test_injection_by_method():
    """Test methods can also be used as spokes."""
    def_file = """
    - path: make_codec
    """
    hub: Hub = scanned_hub(def_file)
    assert isinstance(hub.get_spoke(Codec), TomlCodec)


def test_only_packages():
    """Test ONLY_PACKAGES environment variable does filter the modules to be used when looking for spoke candidates to be returned."""
    with mock.patch.dict("os.environ", {f"{ENV_VARS_PREFIX}ONLY_PACKAGES": "imaginary_module1,imaginary_module2"}, clear=True):
        with mock.patch(
            "pyspokes.loading.discovery._discover_spoke_files",
            new=lambda report: [
                ("imaginary_module1/spokes.yaml", "imaginary_module1"),
                ("imaginary_module2/spokes.yaml", "imaginary_module2"),
                ("imaginary_module3/spokes.yaml", "imaginary_module3"),
            ],
        ):
            # check that only the expected modules are considered
            candidates = find_spoke_files()

        expected_candidates = [
            ("imaginary_module1/spokes.yaml", "imaginary_module1"),
            ("imaginary_module2/spokes.yaml", "imaginary_module2"),
        ]
        assert len(candidates) == len(expected_candidates)
        for c in candidates:
            assert c in expected_candidates


def test_only_spokes():
    """Test ONLY_SPOKES environment variable does filter the spoke candidates to be returned."""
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
        hub: Hub = scanned_hub(definition)
        candidate_spokes_paths = [c.def_.path for c in hub.find_candidates(Codec)]
        expected_paths = ["JsonCodec", "make_codec"]

        assert len(candidate_spokes_paths) == len(expected_paths) and sorted(candidate_spokes_paths) == sorted(expected_paths)


def test_only_spokes_set_after_hub_creation():
    """ONLY_SPOKES is honoured when it is set after the hub is created but before it first runs."""
    hub = Hub()

    with mock.patch.dict("os.environ", {f"{ENV_VARS_PREFIX}ONLY_SPOKES": f"{FAKE_PACKAGE}.JsonCodec"}, clear=True):
        scanned_hub("- path: JsonCodec\n- path: YamlCodec", hub=hub)

    assert [c.def_.path for c in hub.find_candidates(Codec)] == ["JsonCodec"]


def test_resolution_tracking_set_after_hub_creation():
    """TRACK_RESOLUTIONS is honoured when it is set after the hub is created but before it first runs."""
    hub = Hub()

    with mock.patch.dict("os.environ", {f"{ENV_VARS_PREFIX}TRACK_RESOLUTIONS": "true"}, clear=True):
        scanned_hub("- path: JsonCodec", hub=hub)

    hub.get_spoke(Codec)

    assert hub.get_resolutions()[Codec][0].spoke_class is JsonCodec


def test_required_throws_error_if_not_present():
    """Tests that requesting a spoke of type T with required=True raises a ValueError if no spoke of type T is a valida candidate."""
    definition = """
    - path: JsonCodec
      priority: 2
    """
    hub: Hub = scanned_hub(definition)
    with pytest.raises(SpokeNotFoundError, match="No spoke found for required type"):
        hub.get_spoke(FallbackCodec, required=True)


def test_get_raw_false_spoke_when_raw_spoke_throws_error():
    """Tests that requesting a spoke of type T with raw=False raises a ValueError if spokes as been defined as raw=True."""
    definition = """
    - path: JsonCodec
      raw: True
      priority: 2
    """
    hub: Hub = scanned_hub(definition)
    with pytest.raises(SpokeRawMismatchError, match="is declared raw"):
        hub.get_spoke(JsonCodec, raw=False)


def test_get_raw_false_spokes_when_raw_spoke_throws_error():
    """Tests that requesting spokes of type T with raw=False raises a ValueError if spokes as been defined as raw=True."""
    definition = """
    - path: JsonCodec
      priority: 2

    - path: YamlCodec
      raw: True
      priority: 3
    """
    hub: Hub = scanned_hub(definition)
    with pytest.raises(SpokeRawMismatchError, match="is declared raw"):
        hub.get_spokes(Codec, raw=False)


def test_get_raw_false_spoke():
    """Tests that requesting a spoke of type T with raw=True returns the spoke type."""
    definition = """
    - path: JsonCodec
      raw: True
      priority: 2
    """
    hub: Hub = scanned_hub(definition)
    res = hub.get_spoke(JsonCodec, raw=True)
    assert res == JsonCodec


def test_get_raw_false_spokes():
    """Tests that requesting spokes of type T with raw=True returns the spoke type."""
    definition = """
    - path: JsonCodec
      priority: 1

    - path: YamlCodec
      raw: True
      priority: 2
    """
    hub: Hub = scanned_hub(definition)
    res = hub.get_spokes(Codec, raw=True)
    assert res[0] == YamlCodec and res[1] == JsonCodec


def test_registered_method_as_raw_and_request_as_raw_returns_method():
    """Tests that registering a method as raw and requesting it as raw returns the method itself."""
    definition = """
    - path: make_codec
      raw: True
    """
    hub: Hub = scanned_hub(definition)
    assert hub.get_spoke(Codec, raw=True) == make_codec
    assert hub.get_spoke(Codec) == make_codec


def test_registered_method_and_request_as_raw_returns_method():
    """Tests that registering a method and requesting it as raw returns the method itself."""
    definition = """
    - path: make_codec
    """
    hub: Hub = scanned_hub(definition)
    assert hub.get_spoke(Codec, raw=True) == make_codec


@pytest.mark.parametrize("error", [SpokeNotFoundError, SpokeRawMismatchError])
def test_lookup_errors_are_pyspokes_errors_and_value_errors(error):
    """Lookup errors can be caught as PySpokesError, and still as the ValueError they used to be."""
    assert issubclass(error, PySpokesError)
    assert issubclass(error, ValueError)
