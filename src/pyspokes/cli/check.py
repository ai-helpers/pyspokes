"""Check-spoke command for scanning spoke invocations."""

import inspect
import json
import os
import traceback
from pathlib import Path
from typing import Annotated, Any, Literal

import typer

from .executor import execute_invocation
from .scanner import find_spoke_invocations, get_python_files


def check_spoke(
    path: str | None = typer.Argument(None, help="Path to scan for spoke invocations. Defaults to current path."),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed invocation report"),
    format: Annotated[Literal["json", "table"], typer.Option("--format", "-f", help="Output format: 'json' or 'table'", show_default=True)] = "json",
):
    """
    Scan Python files for spoke retrievals in a given path and report them.

    This command recursively scans Python files in the specified path (or current directory)
    looking for invocations of get_spoke or get_spokes from pyspokes.
    For each invocation found, it:
    - Reports the file, line number, function name, and arguments
    - Executes the invocation with raw=True to get the actual spoke
    - Includes the result or any error in the report

    Note: resolving the requested types requires executing the scanned files,
    so only run this against code you trust.
    """
    if path is None:
        path = os.getcwd()

    scan_path = Path(path)
    if not scan_path.exists():
        typer.echo(f"Error: Path '{path}' does not exist.", err=True)
        raise typer.Exit(code=1)

    report = _build_report(scan_path, verbose=verbose)

    if format == "json":
        _render_json(report)
    elif format == "table":
        _render_table(report, verbose=verbose)


def _build_report(scan_path: Path, verbose: bool) -> dict:
    """Scan for invocations, execute each one, and assemble the report."""
    invocations = find_spoke_invocations(scan_path)

    report: dict[str, Any] = {
        "scan_path": str(scan_path),
        "total_files_scanned": len(get_python_files(scan_path)),
        "total_invocations": len(invocations),
        "invocations": [],
    }

    namespace_cache: dict[str, dict[str, Any]] = {}
    for inv in invocations:
        requested_type_docstring = None
        try:
            execution_result = execute_invocation(inv, namespace_cache)
            result = execution_result["result"]
            had_default = execution_result["had_default"]
            requested_type = execution_result.get("requested_type")
            status = "success"
            used_default = result is None and had_default
            error = None
            result_field = (
                {
                    "type": "default",
                    "message": "No spoke found, would use default value",
                }
                if used_default
                else _serialize_result(result)
            )
            # Extract docstring from requested type
            if requested_type is not None:
                requested_type_docstring = _get_docstring(requested_type)
        except Exception as e:
            status = "error"
            error = {"type": type(e).__name__, "message": str(e)}
            if verbose:
                error["traceback"] = traceback.format_exc()

            used_default = False
            result_field = None
        # Unified report logic
        inv_report = {
            "location": f"{inv['file']}:{inv['line']}",
            "status": status,
            "result": result_field,
            "error": error,
            "used_default": used_default,
            "args": inv["args"],
        }
        if verbose:
            inv_report.update({"requested_type_docstring": requested_type_docstring, "function": inv["function"], "local_name": inv["local_name"]})
        report["invocations"].append(inv_report)

    return report


def _render_json(report: dict) -> None:
    """Print the report as indented JSON."""
    print(json.dumps(report, indent=2))


def _render_table(report: dict, verbose: bool) -> None:
    """Print the report as a rich table."""
    from rich.console import Console
    from rich.table import Table

    console = Console()
    table = Table(*(["Spoke type", "Required", "Has default", "Name", "Status"] + (["Docstring"] if verbose else [])))
    for invocation in report["invocations"]:
        args = invocation.get("args", {})
        req_spoke = (args.get("positional") or ["N/A"])[0]
        docstring = invocation.get("requested_type_docstring", "N/A")
        if docstring is None:
            docstring = "No docstring"
        is_required = args.get("keyword", {}).get("required", False)
        has_default = "default" in args.get("keyword", {})
        table.add_row(
            *(
                [
                    str(req_spoke),
                    f"[bold yellow]{str(is_required)}[/bold yellow]" if is_required else str(is_required),
                    str(has_default),
                    args.get("keyword", {}).get("name", "N/A"),
                    f"[bold red]{invocation['status']}[/bold red]"
                    if invocation["status"] == "error"
                    else f"[bold green]{invocation['status']}[/bold green]",
                ]
                + ([docstring] if verbose else [])
            )
        )
    console.print(table)


def _serialize_result(obj: Any) -> Any:
    """Serialize the result for JSON output. Handles various types that might be returned."""
    if obj is None:
        return None
    if isinstance(obj, list):
        return [_serialize_result(r) for r in obj]
    if isinstance(obj, type):
        return {"type": "class", "name": obj.__name__, "module": obj.__module__, "qualname": obj.__qualname__}
    elif callable(obj):
        return {
            "type": "callable",
            "name": getattr(obj, "__name__", str(obj)),
            "module": getattr(obj, "__module__", "unknown"),
            "qualname": getattr(obj, "__qualname__", str(obj)),
        }
    else:
        return {"type": "object", "class": type(obj).__name__, "module": type(obj).__module__, "repr": repr(obj)}


def _get_docstring(obj: Any) -> str | None:
    """
    Extract and clean the docstring from an object.

    Returns the docstring if available, otherwise None.
    Only returns the object's own docstring, not inherited ones.
    """
    try:
        # Use __doc__ directly to avoid getting inherited docstrings
        # inspect.getdoc() would return parent class docstrings
        doc = obj.__doc__
        if doc:
            # Clean up the docstring like inspect.getdoc() does
            return inspect.cleandoc(doc)
        return None
    except Exception:
        return None
