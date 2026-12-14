"""Every Apple name macintile uses exists in the installed pyobjc.

pyobjc builds its modules when the program runs, so a type checker cannot
see whether ``Quartz.kCGEventLeftMouseDown`` or ``NSWorkspace`` exists: a
misspelling, or an API missing on an older macOS, would only fail when that
line runs. These tests read the source and ask pyobjc about every name, so
they fail in CI instead, on each macOS version CI runs on.

They also check the type stubs in ``typings/`` against pyobjc: a stub may
only declare names (and methods) that really exist.
"""

from __future__ import annotations

import ast
import importlib
import sys
from pathlib import Path

import pytest

if sys.platform != "darwin":
    pytest.skip("pyobjc runs only on macOS", allow_module_level=True)

ROOT = Path(__file__).resolve().parent.parent
NATIVE = ROOT / "src" / "macintile" / "native"
TYPINGS = ROOT / "typings"

PYOBJC_MODULES = {
    "AppKit",
    "ApplicationServices",
    "CoreFoundation",
    "CoreWLAN",
    "Foundation",
    "Quartz",
    "objc",
    "PyObjCTools",
    "PyObjCTools.AppHelper",
    "PyObjCTools.MachSignals",
}


def _exists(module: str, name: str) -> bool:
    mod = importlib.import_module(module)
    if hasattr(mod, name):
        return True
    try:  # PyObjCTools' members are submodules
        importlib.import_module(f"{module}.{name}")
    except ImportError:
        return False
    return True


def used_names(path: Path) -> set[tuple[str, str]]:
    """(module, name) for every pyobjc name ``path`` uses: ``from M import
    n`` and ``alias.n`` after ``import M as alias``."""
    tree = ast.parse(path.read_text(), str(path))
    aliases: dict[str, str] = {}
    found: set[tuple[str, str]] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name in PYOBJC_MODULES:
                    aliases[a.asname or a.name] = a.name
        elif (
            isinstance(node, ast.ImportFrom) and node.module in PYOBJC_MODULES
        ):
            found.update((node.module, a.name) for a in node.names)
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id in aliases
        ):
            found.add((aliases[node.value.id], node.attr))
    return found


def native_names() -> list[tuple[str, str, str]]:
    return sorted(
        (path.name, module, name)
        for path in NATIVE.glob("*.py")
        for module, name in used_names(path)
    )


def stub_names() -> list[tuple[str, str, str | None]]:
    """(module, name, method or None) for every public declaration in
    ``typings/``."""
    out: list[tuple[str, str, str | None]] = []
    for path in TYPINGS.rglob("*.pyi"):
        rel = path.relative_to(TYPINGS).with_suffix("")
        parts = [p for p in rel.parts if p != "__init__"]
        module = ".".join(parts)
        if len(parts) > 1:  # a stub file is its package's submodule
            out.append((".".join(parts[:-1]), parts[-1], None))
        for node in ast.parse(path.read_text(), str(path)).body:
            if isinstance(node, ast.ClassDef):
                if node.name.startswith("_"):
                    continue
                out.append((module, node.name, None))
                out.extend(
                    (module, node.name, item.name)
                    for item in node.body
                    if isinstance(item, ast.FunctionDef)
                    and not item.name.startswith("_")
                )
            elif isinstance(node, ast.FunctionDef):
                if not node.name.startswith("_"):
                    out.append((module, node.name, None))
            elif isinstance(node, ast.AnnAssign) and isinstance(
                node.target, ast.Name
            ):
                if not node.target.id.startswith("_"):
                    out.append((module, node.target.id, None))
            elif isinstance(node, ast.ImportFrom):
                # ``from M import n as n``: an explicit re-export
                out.extend(
                    (module, a.name, None)
                    for a in node.names
                    if a.asname == a.name
                )
    return sorted(out, key=lambda t: (t[0], t[1], t[2] or ""))


@pytest.mark.parametrize("path", sorted(NATIVE.glob("*.py")), ids=str)
def test_native_module_imports(path: Path) -> None:
    importlib.import_module(f"macintile.native.{path.stem}")


@pytest.mark.parametrize(
    ("file", "module", "name"), native_names(), ids=lambda v: str(v)
)
def test_native_name_exists(file: str, module: str, name: str) -> None:
    assert _exists(module, name), f"{file}: {module}.{name} does not exist"


@pytest.mark.parametrize(
    ("module", "name", "method"), stub_names(), ids=lambda v: str(v)
)
def test_stub_name_exists(module: str, name: str, method: str | None) -> None:
    assert _exists(module, name), f"typings: {module}.{name} does not exist"
    if method is not None:
        cls = getattr(importlib.import_module(module), name)
        # a class cluster (NSAttributedString, ...) resolves some methods
        # only on its instances
        found = hasattr(cls, method) or (
            hasattr(cls, "alloc") and hasattr(cls.alloc(), method)
        )
        assert found, f"typings: {module}.{name}.{method} does not exist"


def test_stubs_cover_native() -> None:
    """Every pyobjc name native/ uses is declared in typings/, so pyright
    checks it rather than treating it as unknown."""
    declared = {(m, n) for m, n, meth in stub_names() if meth is None}
    missing = sorted(
        f"{module}.{name} ({file})"
        for file, module, name in native_names()
        if (module, name) not in declared
    )
    assert not missing, "not in typings/: " + ", ".join(missing)
