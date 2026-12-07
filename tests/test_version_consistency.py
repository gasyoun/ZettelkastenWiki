"""The two version declarations must agree.

v0.6.2 was tagged and cut while `pyproject.toml` and `__version__` still said
0.6.1, so a build from that tag labelled itself as its predecessor. One
assertion is cheaper than discovering that on the index.
"""

import re
from pathlib import Path

import zettelkastenwiki

ROOT = Path(__file__).resolve().parent.parent


def _pyproject_version() -> str:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    assert match, 'no `version = "..."` line in pyproject.toml'
    return match.group(1)


def test_pyproject_and_dunder_version_agree():
    assert _pyproject_version() == zettelkastenwiki.__version__


def test_version_is_semver_shaped():
    """A tag and a package version are compared as strings elsewhere; keep the
    shape boring so that comparison stays valid."""
    assert re.fullmatch(r"\d+\.\d+\.\d+", zettelkastenwiki.__version__)
