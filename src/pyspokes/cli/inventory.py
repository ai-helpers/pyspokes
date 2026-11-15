"""Inventory command: list the packages and spokes the hub can see."""

import json

import typer

from pyspokes.hub import Hub


def inventory():
    """Print a JSON inventory of every package and spoke found."""
    report_data: dict = {}
    Hub().scan(report=report_data)
    typer.echo(json.dumps(report_data, indent=2))
