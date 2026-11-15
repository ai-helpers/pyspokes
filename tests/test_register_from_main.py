"""Test for registering spokes from __main__ module."""

from pyspokes.hub import Hub


def test_register_spoke_from_main_module():
    """Test that register_spoke works when called from __main__ module."""

    # Create a mock class that appears to be from __main__
    class MockClass:
        pass

    # Simulate the class being from __main__
    MockClass.__module__ = "__main__"
    MockClass.__qualname__ = "MockClass"

    # Create a new hub instance
    hub = Hub()
    hub.disable_discovery()  # Disable automatic scanning

    # This should NOT raise ModuleNotFoundError
    hub.register_spoke(MockClass, name="test_main", raw=True)

    # Verify the spoke was registered
    assert len(hub._bindings) == 1

    # Verify we can retrieve it
    result = hub.get_spoke(type, name="test_main", raw=True)
    assert result is MockClass


def test_register_spoke_from_main_module_raw_false():
    """Test that register_spoke works with raw=False from __main__ module."""

    class MockClass:
        def __init__(self):
            self.value = 42

    # Simulate the class being from __main__
    MockClass.__module__ = "__main__"
    MockClass.__qualname__ = "MockClass"

    # Create a new hub instance
    hub = Hub()
    hub.disable_discovery()

    # Register with raw=False
    hub.register_spoke(MockClass, name="test_main_instance", raw=False)

    # Verify the spoke was registered
    assert len(hub._bindings) == 1

    # Verify we can retrieve an instance
    result = hub.get_spoke(MockClass, name="test_main_instance")
    assert isinstance(result, MockClass)
    assert result.value == 42


def test_register_function_from_main_module():
    """Test that register_spoke works for functions from __main__ module."""

    def mock_function() -> str:
        return "test_value"

    # Simulate the function being from __main__
    mock_function.__module__ = "__main__"
    mock_function.__qualname__ = "mock_function"

    # Create a new hub instance
    hub = Hub()
    hub.disable_discovery()

    # Register the function
    hub.register_spoke(mock_function, name="test_func", raw=True)

    # Verify the spoke was registered
    assert len(hub._bindings) == 1

    # Verify we can retrieve it
    result = hub.get_spoke(type, name="test_func", raw=True)
    assert result is mock_function
    assert result() == "test_value"


def test_register_spoke_from_normal_module_still_works():
    """Ensure normal module registration still works after our changes."""
    from tests.support import JsonCodec

    # Create a new hub instance
    hub = Hub()
    hub.disable_discovery()

    # Register a class from a normal module
    hub.register_spoke(JsonCodec, name="test_normal", raw=True)

    # Verify the spoke was registered
    assert len(hub._bindings) == 1

    # Verify we can retrieve it
    result = hub.get_spoke(type, name="test_normal", raw=True)
    assert result is JsonCodec
