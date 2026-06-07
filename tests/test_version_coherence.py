"""Version coherence: the single source of truth must match every surface a
procurement reviewer inspects (CHANGELOG latest heading, landing page).

A compliance tool's provenance is the product; four different version strings
across artifacts reads as an unmaintained project. These tests fail the build
on drift so the version is bumped in exactly one place (dcm_anon/_version.py).
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

from dcm_anon._version import __version__

ROOT = Path(__file__).resolve().parent.parent


def _count_test_functions() -> int:
    """Count every ``def test_*`` (module-level or method) across tests/.

    Static AST count — no pytest run — so it is the same number a reviewer gets
    from ``grep -rc 'def test_'`` and cannot be gamed by import side effects.
    """
    total = 0
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                total += 1
    return total


def test_readme_test_count_matches_suite() -> None:
    """The README's advertised test-function count must equal the real count.

    The original '197 tests' claim drifted from the actual suite; this guard
    makes the easy-to-verify number provably honest, since the credibility of
    every hard-to-verify claim rests on the easy ones being right.
    """
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    match = re.search(r"(\d+) test functions", readme)
    assert match is not None, "README must state 'N test functions'"
    claimed = int(match.group(1))
    actual = _count_test_functions()
    assert claimed == actual, f"README claims {claimed} test functions, suite has {actual}"


def test_changelog_latest_versioned_heading_matches() -> None:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(r"^## \[(\d+\.\d+\.\d+)\]", text, re.MULTILINE)
    assert match is not None, "no versioned '## [X.Y.Z]' heading in CHANGELOG.md"
    assert match.group(1) == __version__, (
        f"CHANGELOG latest {match.group(1)!r} != _version {__version__!r}"
    )


def test_citation_cff_version_matches() -> None:
    """CITATION.cff is what a citing paper copies; a stale version there is the
    exact provenance drift this tool sells against. Pin it to _version."""
    text = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    match = re.search(r'^version:\s*"?(\d+\.\d+\.\d+)"?', text, re.MULTILINE)
    assert match is not None, "no 'version:' field in CITATION.cff"
    assert match.group(1) == __version__, (
        f"CITATION.cff version {match.group(1)!r} != _version {__version__!r}"
    )


def test_landing_page_shows_current_version() -> None:
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert f"v{__version__}" in html, (
        f"docs/index.html does not mention v{__version__}"
    )
    # And must not still advertise a stale prior minor.
    assert "v0.4.0" not in html and "v0.5.0" not in html
