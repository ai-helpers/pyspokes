"""Execute scanned spoke invocations to verify they resolve.

Note: resolving the types used at a call site requires importing the scanned
file's dependencies and executing the file itself, so running this against a
path executes the code found there.
"""

import ast
import builtins
import inspect
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pyspokes._constants import LOGGER_NAME
from pyspokes.hub import get_spoke, get_spokes

logger = logging.getLogger(LOGGER_NAME)

# Centralized function name mapping
SPOKE_FUNC_MAP: dict[str, Callable[..., Any]] = {"get_spoke": get_spoke, "get_spokes": get_spokes}


def execute_invocation(invocation: dict, namespace_cache: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    """
    Execute a spoke invocation with raw=True and no default.

    This recreates the call but ensures raw=True is set and removes the default parameter.
    Returns a dict with 'result' and 'had_default' keys.
    Note: Dynamically imports types from the file to resolve custom classes.
    Pass a ``namespace_cache`` dict to reuse file namespaces across invocations
    of one scan, so a file with several invocations is only executed once.
    """
    func_name = invocation["function"]
    func = SPOKE_FUNC_MAP.get(func_name)
    if not func:
        raise ValueError(f"Unknown function: {func_name}")

    # Copy builtins so evaluated arguments can't leak names into the real builtins module
    safe_namespace = dict(vars(builtins))

    # Add imports from the file being analyzed
    if namespace_cache is not None and invocation["file"] in namespace_cache:
        file_namespace = namespace_cache[invocation["file"]]
    else:
        file_namespace = _build_file_namespace(invocation["file"])
        if namespace_cache is not None:
            namespace_cache[invocation["file"]] = file_namespace
    safe_namespace.update(file_namespace)

    # Parse positional arguments
    args = []
    requested_type = None  # Track the first argument (requested type)
    for i, arg_str in enumerate(invocation["args"]["positional"]):
        try:
            arg_value = ast.literal_eval(arg_str)
            args.append(arg_value)
        except (ValueError, SyntaxError):
            try:
                arg_value = eval(arg_str, {"__builtins__": safe_namespace}, safe_namespace)
                args.append(arg_value)
                # Capture the first positional argument as the requested type
                if i == 0:
                    requested_type = arg_value
            except Exception as e:
                raise ValueError(f"Cannot evaluate positional argument '{arg_str}'. " f"Error: {e}") from e

    # Parse keyword arguments
    kwargs = {}
    had_default = False
    original_default = None

    for key, value_str in invocation["args"]["keyword"].items():
        if key == "default":
            had_default = True
            original_default = value_str
            continue
        try:
            kwargs[key] = ast.literal_eval(value_str)
        except (ValueError, SyntaxError):
            try:
                kwargs[key] = eval(value_str, {"__builtins__": safe_namespace}, safe_namespace)
            except Exception:
                kwargs[key] = value_str

    kwargs["raw"] = True
    result = func(*args, **kwargs)
    return {"result": result, "had_default": had_default, "original_default": original_default, "requested_type": requested_type}


def _build_file_namespace(filepath: str) -> dict[str, Any]:
    """
    Build a namespace dictionary from the imports in a Python file.

    This allows us to resolve custom types used in get_spoke calls.
    """
    import sys

    namespace: dict[str, Any] = {}

    try:
        with open(filepath, encoding="utf-8") as f:
            source = f.read()

        tree = ast.parse(source, filename=filepath)

        # Determine the package path for resolving relative imports
        file_path = Path(filepath).resolve()
        package_path = _get_package_path(file_path)

        # Add package parent to sys.path temporarily to enable imports
        path_added = False
        if package_path and package_path.parent not in [Path(p) for p in sys.path]:
            sys.path.insert(0, str(package_path.parent))
            path_added = True

        try:
            # First, add classes and functions defined in the file itself
            # We need to actually execute the code to get the class/function objects
            try:
                exec_namespace: dict[str, Any] = {}
                exec(compile(tree, filepath, "exec"), exec_namespace)
                # Add all classes and functions to namespace
                for name, obj in exec_namespace.items():
                    if not name.startswith("_") and (inspect.isclass(obj) or inspect.isfunction(obj)):
                        namespace[name] = obj
            except Exception as e:
                logger.debug(f"Could not execute file to extract classes/functions: {e}")

            for node in ast.walk(tree):
                # Handle "from module import name" and "from module import name as alias"
                if isinstance(node, ast.ImportFrom):
                    module_name = node.module

                    # Handle relative imports
                    if node.level > 0:
                        # This is a relative import
                        module_name = _resolve_relative_import(file_path, package_path, node.level, node.module)
                        if not module_name:
                            # Could not resolve relative import
                            continue

                    if module_name:
                        try:
                            module = __import__(module_name, fromlist=[alias.name for alias in node.names])
                            for alias in node.names:
                                if alias.name == "*":
                                    # Skip wildcard imports for safety
                                    continue
                                try:
                                    obj = getattr(module, alias.name)
                                    local_name = alias.asname if alias.asname else alias.name
                                    namespace[local_name] = obj
                                except AttributeError:
                                    # Name doesn't exist in module, skip
                                    continue
                        except (ImportError, ModuleNotFoundError) as e:
                            # Module can't be imported, skip
                            logger.debug(f"Could not import {module_name}: {e}")
                            continue

                # Handle "import module" and "import module as alias"
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        try:
                            module = __import__(alias.name)
                            local_name = alias.asname if alias.asname else alias.name
                            namespace[local_name] = module
                        except (ImportError, ModuleNotFoundError):
                            # Module can't be imported, skip
                            continue
        finally:
            # Clean up sys.path
            if path_added:
                sys.path.remove(str(package_path.parent))

    except Exception as e:
        # If we can't build namespace, just return empty dict
        logger.debug(f"Could not build namespace for {filepath}: {e}")

    return namespace


def _get_package_path(file_path: Path) -> Path:
    """
    Get the package path for a Python file by walking up the directory tree
    until we find a directory without __init__.py.
    """
    current = file_path.parent
    package_root = current

    while current.parent != current:  # Not at filesystem root
        parent = current.parent
        init_file = parent / "__init__.py"
        if not init_file.exists():
            break
        package_root = parent
        current = parent

    return package_root


def _resolve_relative_import(file_path: Path, package_path: Path | None, level: int, module: str | None) -> str | None:
    """
    Resolve a relative import to an absolute module name.

    Args:
        file_path: Path to the file containing the import
        package_path: Root path of the package
        level: Number of dots in the relative import (1 for ., 2 for .., etc.)
        module: The module name after the dots (can be None for imports like "from . import foo")

    Returns:
        Absolute module name, or None if it cannot be resolved
    """
    if not package_path:
        return None

    # Start from the directory containing the file
    current = file_path.parent

    # Go up 'level' directories (level 1 means current package, level 2 means parent, etc.)
    for _ in range(level - 1):
        if current.parent == current:  # At filesystem root
            return None
        current = current.parent

    # Build the module path from the package root
    try:
        relative_to_package = current.relative_to(package_path.parent)
        parts = list(relative_to_package.parts)

        # Add the module name if provided
        if module:
            parts.append(module)

        # Convert path parts to module name
        if parts:
            return ".".join(parts)
        else:
            # This shouldn't happen, but return package name as fallback
            return package_path.name if package_path else None
    except ValueError:
        # current is not relative to package_path.parent
        return None
