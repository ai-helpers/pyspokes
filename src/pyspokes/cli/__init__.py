"""Command-line interface for pyspokes.

The CLI needs the optional ``cli`` extra (``pip install "pyspokes[cli]"``). Nothing in this
package is imported by the core library, so ``import pyspokes`` never requires it.
"""

import sys

_CLI_DEPENDENCIES = {"typer", "rich", "click"}


def main():
    """Main entry point for the CLI."""
    try:
        from .app import run
    except ModuleNotFoundError as error:
        if error.name is None or error.name.split(".")[0] not in _CLI_DEPENDENCIES:
            raise
        sys.exit(f"The pyspokes command line needs the 'cli' extra ({error.name} is not installed).\nInstall it with: pip install \"pyspokes[cli]\"")
    run()
