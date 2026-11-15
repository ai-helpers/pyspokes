"""Tests for docstring extraction in check command."""

import json
import tempfile
from pathlib import Path

from typer.testing import CliRunner

from pyspokes.cli.app import cli_app

runner = CliRunner()


def test_check_spoke_includes_builtin_type_docstring():
    """Test that check includes docstrings for built-in types."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("""
from pyspokes import get_spoke

result = get_spoke(str)
""")
        temp_file = f.name

    try:
        result = runner.invoke(cli_app, ["check", temp_file, "--verbose"])
        assert result.exit_code == 0

        report = json.loads(result.stdout)

        # Should have found 1 invocation
        assert report["total_invocations"] == 1

        # Check that docstring is present and contains expected content
        inv = report["invocations"][0]
        assert "requested_type_docstring" in inv
        assert inv["requested_type_docstring"] is not None
        # str docstring should mention "string"
        assert "string" in inv["requested_type_docstring"].lower()

    finally:
        Path(temp_file).unlink()


def test_check_spoke_includes_custom_class_docstring():
    """Test that check includes docstrings for custom classes."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("""
from pyspokes import get_spoke

class CustomSpoke:
    '''A custom spoke class with a unique docstring marker: CUSTOM_DOCSTRING_TEST'''
    pass

result = get_spoke(CustomSpoke)
""")
        temp_file = f.name

    try:
        result = runner.invoke(cli_app, ["check", temp_file, "--verbose"])
        assert result.exit_code == 0

        report = json.loads(result.stdout)

        # Should have found 1 invocation
        assert report["total_invocations"] == 1

        # Check that custom class docstring is present
        inv = report["invocations"][0]
        assert "requested_type_docstring" in inv
        assert inv["requested_type_docstring"] is not None
        assert "CUSTOM_DOCSTRING_TEST" in inv["requested_type_docstring"]

    finally:
        Path(temp_file).unlink()


def test_check_spoke_includes_docstring_in_verbose_mode():
    """Test that docstrings are included in verbose mode."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("""
from pyspokes import get_spoke, get_spokes

result1 = get_spoke(int)
result2 = get_spokes(float)
""")
        temp_file = f.name

    try:
        result = runner.invoke(cli_app, ["check", temp_file, "--verbose"])
        assert result.exit_code == 0

        report = json.loads(result.stdout)

        # Should have found 2 invocations
        assert report["total_invocations"] == 2

        # Check that both have docstrings
        for inv in report["invocations"]:
            assert "requested_type_docstring" in inv
            assert inv["requested_type_docstring"] is not None
            # Also check that verbose fields are present
            assert "function" in inv
            assert "args" in inv

    finally:
        Path(temp_file).unlink()


def test_check_spoke_handles_missing_docstring():
    """Test that check handles classes without docstrings gracefully."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("""
from pyspokes import get_spoke

class NoDocstring:
    pass

result = get_spoke(NoDocstring)
""")
        temp_file = f.name

    try:
        result = runner.invoke(cli_app, ["check", temp_file, "--verbose"])
        assert result.exit_code == 0

        report = json.loads(result.stdout)

        # Should have found 1 invocation
        assert report["total_invocations"] == 1

        # Check that docstring field exists but may be None
        inv = report["invocations"][0]
        assert "requested_type_docstring" in inv
        # No docstring means it should be None
        assert inv["requested_type_docstring"] is None

    finally:
        Path(temp_file).unlink()
