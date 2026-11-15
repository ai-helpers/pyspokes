"""Sphinx configuration for the PySpokes documentation."""

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version

project = "PySpokes"
author = "AI Helpers"
copyright = "2026, AI Helpers"

try:
    release = _pkg_version("pyspokes")
except PackageNotFoundError:
    release = "0.1.0"
version = release

extensions = [
    "myst_parser",
    "sphinx.ext.autodoc",
]

autodoc_member_order = "bysource"
autodoc_typehints = "description"

myst_enable_extensions = [
    "colon_fence",
]
myst_heading_anchors = 4

exclude_patterns = ["_build"]

html_theme = "furo"
html_title = f"PySpokes {release}"
html_static_path = ["_static"]
