"""Static AST scanning for pyspokes spoke invocations in Python source files."""

import ast
import logging
from pathlib import Path

from pyspokes._constants import LOGGER_NAME

logger = logging.getLogger(LOGGER_NAME)

SPOKE_FUNCTION_NAMES = ["get_spoke", "get_spokes"]


def get_python_files(scan_path: Path) -> list[Path]:
    """Return a list of Python files to scan from the given path."""
    if scan_path.is_file():
        return [scan_path] if scan_path.suffix == ".py" else []
    return list(scan_path.rglob("*.py"))


def find_spoke_invocations(scan_path: Path) -> list[dict]:
    """
    Recursively scan Python files for get_spoke/get_spokes invocations.

    Returns a list of dictionaries containing invocation details.
    """
    invocations = []
    for python_file in get_python_files(scan_path):
        try:
            with open(python_file, encoding="utf-8") as f:
                source = f.read()

            # Parse the file
            tree = ast.parse(source, filename=str(python_file))

            # Find imports from pyspokes
            import_info = _extract_import_info(tree)

            # Find all function calls
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    invocation = _check_spoke_call(node, import_info, str(python_file))
                    if invocation:
                        invocations.append(invocation)

        except Exception as e:
            logger.debug(f"Error parsing {python_file}: {e}")
            continue

    return invocations


def _extract_import_info(tree: ast.AST) -> dict[str, str]:
    """
    Extract import information to map function names to their source.

    Returns a dict mapping local names to their original function names.
    For example: {"get_it": "get_spoke", "fetch_spokes": "get_spokes"}
    """
    import_map = {}

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            # Check for "from pyspokes import ..."
            if node.module in ["pyspokes", "pyspokes.hub"]:
                for alias in node.names:
                    original_name = alias.name
                    local_name = alias.asname if alias.asname else alias.name

                    # Track get_spoke and get_spokes
                    if original_name in SPOKE_FUNCTION_NAMES:
                        import_map[local_name] = original_name

        elif isinstance(node, ast.Import):
            # Check for "import pyspokes" or "import pyspokes as ..."
            for alias in node.names:
                if alias.name == "pyspokes":
                    local_name = alias.asname if alias.asname else "pyspokes"
                    # Mark that we can use pyspokes.get_spoke, etc.
                    for function_name in SPOKE_FUNCTION_NAMES:
                        import_map[f"{local_name}.{function_name}"] = function_name

    return import_map


def _check_spoke_call(node: ast.Call, import_info: dict[str, str], filename: str) -> dict | None:
    """
    Check if a function call is a get_spoke/get_spokes invocation.

    Returns invocation details if it's a valid spoke call, None otherwise.
    """
    func_name = None
    original_func = None

    # Handle simple function calls: get_spoke(...)
    if isinstance(node.func, ast.Name):
        func_name = node.func.id
        original_func = import_info.get(func_name)

    # Handle attribute calls: pyspokes.get_spoke(...)
    elif isinstance(node.func, ast.Attribute):
        if isinstance(node.func.value, ast.Name):
            full_name = f"{node.func.value.id}.{node.func.attr}"
            original_func = import_info.get(full_name)
            func_name = full_name

    # If this is a valid spoke call
    if original_func in SPOKE_FUNCTION_NAMES:
        # Extract arguments
        args = _extract_call_args(node)

        return {"file": filename, "line": node.lineno, "function": original_func, "local_name": func_name, "args": args}

    return None


def _extract_call_args(node: ast.Call) -> dict:
    """
    Extract arguments from a function call node.

    Returns a dict with positional and keyword arguments.
    """
    positional = [ast.unparse(arg) for arg in node.args]
    keyword = {keyword.arg: ast.unparse(keyword.value) for keyword in node.keywords}
    return {"positional": positional, "keyword": keyword}
