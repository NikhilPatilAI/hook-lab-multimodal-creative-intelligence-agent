"""The ``hooklab`` command line."""

from __future__ import annotations

import typer

from hooklab_core import __version__

app = typer.Typer(
    name="hooklab",
    help="Hook Lab: know whether your first 5 seconds will hold viewers, before you post.",
    no_args_is_help=True,
    add_completion=False,
)


@app.callback()
def main() -> None:
    """Hook Lab command line."""


@app.command()
def version() -> None:
    """Print the Hook Lab version."""
    typer.echo(__version__)
