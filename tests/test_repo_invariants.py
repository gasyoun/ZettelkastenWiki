"""Mechanically verifiable repository invariants (moved out of CLAUDE.md prose)."""

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG_DIR = ROOT / "zettelkastenwiki"


def test_core_has_no_runtime_dependencies():
    """Core stays stdlib-only; anything needing a dependency is an extra."""
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r"^dependencies\s*=\s*(\[[^\]]*\])", text, re.MULTILINE)
    assert match, "no dependencies = [...] in pyproject.toml"
    assert match.group(1) == "[]", f"core dependencies must be empty, got {match.group(1)}"


def test_core_imports_are_stdlib_only():
    """Every module in zettelkastenwiki/ (except optional-extra og.py) uses stdlib only."""
    allowed_non_stdlib = {"og.py": {"PIL"}}
    violations = []
    for path in sorted(PKG_DIR.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        allowed = allowed_non_stdlib.get(path.name, set())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if top not in sys.stdlib_module_names and top != "zettelkastenwiki" and top not in allowed:
                        violations.append(f"{path.name}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                top = node.module.split(".")[0]
                if top not in sys.stdlib_module_names and top != "zettelkastenwiki" and top not in allowed:
                    violations.append(f"{path.name}: from {node.module}")
    assert not violations, f"Non-stdlib imports in core: {violations}"


def test_no_brand_strings_in_core():
    """No brand string may live in runtime string literals in the core package."""
    brands = ("ors-faq", "ors_faq", "samskrtam.ru", "гасунс", "gasūns", "gasuns")
    hits = []
    for path in sorted(PKG_DIR.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docstrings = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant):
                    docstrings.add(id(node.body[0].value))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
                low = node.value.lower()
                for brand in brands:
                    if brand in low:
                        hits.append(f"{path.name}:{node.lineno}: {brand}")
    assert not hits, f"Brand strings found in core runtime literals: {hits}"


def test_no_utf8_bom_in_repo_files():
    """Windows UTF-8 discipline: no BOM in source, config, or docs."""
    exts = {".py", ".md", ".toml", ".yml", ".yaml", ".json"}
    bom_files = []
    for folder in (PKG_DIR, ROOT / "tests", ROOT / "scripts", ROOT / "tools", ROOT / ".github"):
        if not folder.exists():
            continue
        for path in folder.rglob("*"):
            if path.is_file() and path.suffix in exts:
                if path.read_bytes().startswith(b"\xef\xbb\xbf"):
                    bom_files.append(str(path.relative_to(ROOT)))
    for path in ROOT.iterdir():
        if path.is_file() and path.suffix in exts:
            if path.read_bytes().startswith(b"\xef\xbb\xbf"):
                bom_files.append(path.name)
    assert not bom_files, f"UTF-8 BOM found in: {bom_files}"
