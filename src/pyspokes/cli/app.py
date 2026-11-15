"""Typer application wiring the pyspokes commands together."""

import logging
from logging import ERROR

import typer

from pyspokes._constants import LOGGER_NAME

from .check import check_spoke as check_spoke_cmd
from .inventory import inventory as inventory_cmd

cli_app = typer.Typer()

logger = logging.getLogger(LOGGER_NAME)
if not logger.hasHandlers():
    handler = logging.StreamHandler()
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)

# Register commands
cli_app.command()(inventory_cmd)
cli_app.command(name="check")(check_spoke_cmd)


@cli_app.command(name="status")
def status_cmd(
    path: str | None = typer.Argument(None, help="Path to scan for spoke invocations. Defaults to current path."),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable verbose output"),
):
    """Check spoke status (alias for check --format table)."""
    return check_spoke_cmd(path=path, format="table", verbose=verbose)


def run():
    """Run the CLI application."""
    # Keep CLI logging quiet without changing the library logger during import.
    logger.setLevel(ERROR)
    cli_app()


if __name__ == "__main__":
    run()
