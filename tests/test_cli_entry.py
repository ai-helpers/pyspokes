import logging
import sys

import pytest

from pyspokes import cli
from pyspokes._constants import LOGGER_NAME


@pytest.fixture(autouse=True)
def restore_pyspokes_logger():
    """Undo the logger level and handlers the CLI sets up, so other tests still see warnings."""
    logger = logging.getLogger(LOGGER_NAME)
    level, handlers = logger.level, logger.handlers[:]
    yield
    logger.setLevel(level)
    logger.handlers[:] = handlers


def _forget_cli_modules(monkeypatch):
    """Force the CLI modules to be imported again by the entry point."""
    for name in list(sys.modules):
        if name.startswith("pyspokes.cli."):
            monkeypatch.delitem(sys.modules, name)


def test_main_explains_how_to_install_the_cli_extra(monkeypatch):
    """Exit with install instructions when the optional CLI dependencies are missing."""
    _forget_cli_modules(monkeypatch)
    monkeypatch.setitem(sys.modules, "typer", None)

    with pytest.raises(SystemExit) as exit_info:
        cli.main()

    assert 'pip install "pyspokes[cli]"' in str(exit_info.value)


def test_main_does_not_hide_unrelated_import_errors(monkeypatch):
    """Let import errors that are not about the CLI dependencies surface unchanged."""
    _forget_cli_modules(monkeypatch)
    monkeypatch.setitem(sys.modules, "pyspokes.cli.inventory", None)

    with pytest.raises(ModuleNotFoundError):
        cli.main()


def test_main_runs_the_cli_application(monkeypatch):
    """Run the Typer application when the CLI dependencies are available."""
    monkeypatch.setattr(sys, "argv", ["pyspokes-cli", "--help"])

    with pytest.raises(SystemExit) as exit_info:
        cli.main()

    assert exit_info.value.code == 0
