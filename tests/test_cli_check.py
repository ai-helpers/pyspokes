"""Tests for the check CLI command."""

import json
import tempfile
from pathlib import Path

from typer.testing import CliRunner

from pyspokes.cli.app import cli_app

runner = CliRunner()


def test_check_spoke_single_file():
    """Test check command on a single file."""
    # Create a temporary Python file with spoke invocations
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("""
from pyspokes import get_spoke, get_spokes

result1 = get_spoke(str)
result2 = get_spokes(int, name="test")
""")
        temp_file = f.name

    try:
        # Run the check command
        result = runner.invoke(cli_app, ["check", temp_file, "--verbose"])

        # Verify command succeeded
        assert result.exit_code == 0

        # Parse the JSON output directly (no prefix message)
        report = json.loads(result.stdout)

        # Verify the report structure
        assert "scan_path" in report
        assert "total_files_scanned" in report
        assert "total_invocations" in report
        assert "invocations" in report

        # Should have scanned 1 file
        assert report["total_files_scanned"] == 1

        # Should have found 2 invocations
        assert report["total_invocations"] == 2
        assert len(report["invocations"]) == 2

        # Check first invocation (get_spoke)
        inv1 = report["invocations"][0]
        assert inv1["function"] == "get_spoke"
        assert inv1["local_name"] == "get_spoke"
        line1 = int(inv1["location"].split(":")[-1])
        assert line1 == 4
        assert inv1["args"]["positional"] == ["str"]
        # Check execution result fields
        assert "status" in inv1
        assert "result" in inv1
        assert "error" in inv1
        assert "used_default" in inv1

        # Check second invocation (get_spokes)
        inv2 = report["invocations"][1]
        assert inv2["function"] == "get_spokes"
        assert inv2["local_name"] == "get_spokes"
        line2 = int(inv2["location"].split(":")[-1])
        assert line2 == 5
        assert inv2["args"]["positional"] == ["int"]
        assert inv2["args"]["keyword"]["name"] == "'test'"
        # Check execution result fields
        assert "status" in inv2
        assert "result" in inv2
        assert "error" in inv2
        assert "used_default" in inv2

    finally:
        # Clean up
        Path(temp_file).unlink()


def test_check_spoke_with_aliases():
    """Test check command correctly handles import aliases."""
    # Create a temporary Python file with various import styles
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("""
from pyspokes import get_spoke as gp
from pyspokes.hub import get_spokes

result1 = gp(str)
result2 = get_spokes(int)
""")
        temp_file = f.name

    try:
        result = runner.invoke(cli_app, ["check", temp_file, "--verbose"])
        assert result.exit_code == 0

        report = json.loads(result.stdout)

        # Should have found 2 invocations
        assert report["total_invocations"] == 2

        # Check that alias is tracked correctly
        inv1 = report["invocations"][0]
        assert inv1["function"] == "get_spoke"
        assert inv1["local_name"] == "gp"

    finally:
        Path(temp_file).unlink()


def test_check_spoke_ignores_wrong_imports():
    """Test that check ignores get_spoke from other modules."""
    # Create a temporary Python file
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("""
from some_other_module import get_spoke
from pyspokes import get_spoke as real_gp

result1 = get_spoke(str)  # Should be ignored
result2 = real_gp(int)      # Should be detected
""")
        temp_file = f.name

    try:
        result = runner.invoke(cli_app, ["check", temp_file, "--verbose"])
        assert result.exit_code == 0

        report = json.loads(result.stdout)

        # Should only find 1 invocation (the real_gp one)
        assert report["total_invocations"] == 1
        assert report["invocations"][0]["local_name"] == "real_gp"

    finally:
        Path(temp_file).unlink()


def test_check_spoke_directory():
    """Test check command on a directory."""
    # Create a temporary directory with multiple Python files
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)

        # Create first file
        file1 = tmpdir_path / "file1.py"
        file1.write_text("""
from pyspokes import get_spoke
result = get_spoke(str)
""")

        # Create second file
        file2 = tmpdir_path / "file2.py"
        file2.write_text("""
from pyspokes import get_spokes
result = get_spokes(int)
""")

        # Run check on the directory
        result = runner.invoke(cli_app, ["check", str(tmpdir_path)])
        assert result.exit_code == 0

        report = json.loads(result.stdout)

        # Should have scanned 2 files
        assert report["total_files_scanned"] == 2

        # Should have found 2 invocations (1 in each file)
        assert report["total_invocations"] == 2


def test_check_spoke_module_import():
    """Test check with module-level imports."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("""
import pyspokes
import pyspokes as cp

result1 = pyspokes.get_spoke(str)
result2 = cp.get_spokes(int)
""")
        temp_file = f.name

    try:
        result = runner.invoke(cli_app, ["check", temp_file, "--verbose"])
        assert result.exit_code == 0

        report = json.loads(result.stdout)

        # Should have found 2 invocations
        assert report["total_invocations"] == 2

        # Check the local names
        assert report["invocations"][0]["local_name"] == "pyspokes.get_spoke"
        assert report["invocations"][1]["local_name"] == "cp.get_spokes"

    finally:
        Path(temp_file).unlink()


def test_check_spoke_nonexistent_path():
    """Test check with a non-existent path."""
    result = runner.invoke(cli_app, ["check", "/nonexistent/path"])
    assert result.exit_code == 1


def test_check_spoke_with_import_aliases():
    """Test check resolves aliased imports back to the original function names."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("""
from pyspokes import get_spoke as gp, get_spokes
import pyspokes as cp

result1 = gp(str)
result2 = get_spokes(int)
result3 = cp.get_spoke(float)
result4 = cp.get_spokes(bool)
""")
        temp_file = f.name

    try:
        result = runner.invoke(cli_app, ["check", temp_file, "--verbose"])
        assert result.exit_code == 0

        report = json.loads(result.stdout)

        # Should have found 4 invocations
        assert report["total_invocations"] == 4

        # Check each invocation
        assert report["invocations"][0]["function"] == "get_spoke"
        assert report["invocations"][0]["local_name"] == "gp"

        assert report["invocations"][1]["function"] == "get_spokes"
        assert report["invocations"][1]["local_name"] == "get_spokes"

        assert report["invocations"][2]["function"] == "get_spoke"
        assert report["invocations"][2]["local_name"] == "cp.get_spoke"

        assert report["invocations"][3]["function"] == "get_spokes"
        assert report["invocations"][3]["local_name"] == "cp.get_spokes"

    finally:
        Path(temp_file).unlink()


def test_check_spoke_ignores_other_pyspokes_functions():
    """Test check only reports get_spoke/get_spokes, not other names imported from pyspokes."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("""
from pyspokes import disable_discovery, register_spoke

disable_discovery()
register_spoke(str)
""")
        temp_file = f.name

    try:
        result = runner.invoke(cli_app, ["check", temp_file])
        assert result.exit_code == 0
        assert json.loads(result.stdout)["total_invocations"] == 0

    finally:
        Path(temp_file).unlink()
