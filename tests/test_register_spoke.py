import logging

from pyspokes.hub import Hub
from tests.support import JsonCodec, YamlCodec, make_codec, make_json_codec, scanned_hub


def test_registering_programmatically_is_same_as_implicit_registering():
    """Verify explicit registration matches registration from spoke definitions."""
    definition = """
    - path: JsonCodec
      priority: 2
      name: sample_name

    - path: YamlCodec
      priority: 2
      raw: True

    - path: make_codec
      priority: 1

    - path: make_json_codec
      priority: 1
    """
    implicit_hub: Hub = scanned_hub(definition)

    explicit_hub: Hub = Hub()

    explicit_hub.register_spoke(JsonCodec, priority=2, name="sample_name")
    explicit_hub.register_spoke(YamlCodec, priority=2, raw=True)
    explicit_hub.register_spoke(make_codec, priority=1)
    explicit_hub.register_spoke(make_json_codec, priority=1)

    implicit_map = {stub.type_: stub for stub in implicit_hub._bindings}
    explicit_map = {stub.type_: stub for stub in explicit_hub._bindings}

    assert set(implicit_map.keys()) == set(explicit_map.keys())

    # Compare each spoke configuration
    for spoke_type in implicit_map.keys():
        impl_stub = implicit_map[spoke_type]
        expl_stub = explicit_map[spoke_type]

        # Compare SpokeDef attributes. We ignore 'path' as it may differ in representation due to how
        # we patch the module for implicit registration during the tests
        assert impl_stub.def_.priority == expl_stub.def_.priority
        assert impl_stub.def_.name == expl_stub.def_.name
        assert impl_stub.def_.raw == expl_stub.def_.raw


def test_disable_parsing_blocks_loading_spoke_definitions_from_sys_modules():
    """Verify disabling scanning prevents spoke definitions from being loaded."""
    definition = """
    - path: JsonCodec
      priority: 2
    """
    hub: Hub = Hub()
    hub.disable_discovery()
    hub = scanned_hub(definition, hub=hub)
    assert len(hub._bindings) == 0


def test_register_with_class_in_same_module():
    """Verify a class defined in the test module can be registered."""

    class TestClass:
        pass

    hub: Hub = Hub()
    hub.register_spoke(TestClass)
    assert len(hub._bindings) == 1
    stub = hub._bindings[0]
    assert stub.type_ == TestClass
    assert hub.get_spoke(TestClass, raw=True) == TestClass


def test_register_with_method_in_same_module():
    """Verify a method defined in the test module can be registered."""

    class TestClass:
        pass

    def test_method() -> TestClass:
        return TestClass()

    hub: Hub = Hub()
    hub.register_spoke(test_method)
    assert len(hub._bindings) == 1
    stub = hub._bindings[0]
    assert stub.type_ == TestClass
    assert hub.get_spoke(TestClass, raw=True) == test_method


def test_unannotated_factory_is_called_once_and_cached(caplog):
    """Verify that type inference does not execute an unannotated factory twice."""

    class TestClass:
        pass

    calls = 0

    def test_factory():
        nonlocal calls
        calls += 1
        return TestClass()

    hub = Hub()
    with caplog.at_level(logging.WARNING, logger="pyspokes"):
        hub.register_spoke(test_factory)

    result = hub.get_spoke(TestClass)

    assert calls == 1
    assert isinstance(result, TestClass)
    assert "has no return annotation" in caplog.text
