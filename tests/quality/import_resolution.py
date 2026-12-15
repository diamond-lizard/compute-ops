#!/usr/bin/env python3
# Resolve checkout modules and bare test helpers for make imports.
"""Map import names to source files without relying on pytest collection order."""

import sys
from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable


def module_name(path: Path) -> str:
    """Resolve checkout paths to module names, treating initializers as packages."""
    relative = path.relative_to("src") if path.is_relative_to("src") else path
    stem = relative.parent if path.name == "__init__.py" else relative.with_suffix("")
    return ".".join(stem.parts)


def module_paths(paths: Iterable[Path]) -> dict[str, Path]:
    """Prefer a regular package over its same-named module in either scan order."""
    modules: dict[str, Path] = {}
    for path in paths:
        name = module_name(path)
        if path.name == "__init__.py":
            modules[name] = path
        else:
            modules.setdefault(name, path)
    return modules


class ModuleIndex:
    """Index bare helper names once, preserving real modules and test siblings."""

    def __init__(self, paths: Iterable[Path], runtime_roots: Iterable[str]) -> None:
        """Index non-package test directories and the explicit generic helper path."""
        self.modules = module_paths(paths)
        self._parents: set[str] = set()
        self._runtime = set(runtime_roots)
        self._helpers: dict[str, list[str]] = defaultdict(list)
        for name, path in self.modules.items():
            self._index(name, path)

    def _index(self, name: str, path: Path) -> None:
        parent = name.rpartition(".")[0]
        while parent and parent not in self._parents:
            self._parents.add(parent)
            parent = parent.rpartition(".")[0]
        if path.is_relative_to("src"):
            self._runtime.add(name.partition(".")[0])
        elif self._is_helper(path):
            self._helpers[path.stem].append(name)

    def _is_helper(self, path: Path) -> bool:
        if not path.is_relative_to("tests") or path.name == "__init__.py":
            return False
        if path.parent == Path("tests/generic"):
            return True
        initializer = path.with_name("__init__.py")
        return self.modules.get(module_name(initializer)) != initializer

    def from_target(self, base: str, member: str) -> str:
        """Prefer known submodules over attributes, including namespace portions.

        Static analysis cannot identify a dynamic export masking a submodule.
        """
        child = f"{base}.{member}"
        if child in self.modules or child in self._parents:
            return child
        return base

    def candidates(self, path: Path, target: str) -> tuple[str, ...]:
        """Resolve the imported module or return all plausible bare helper names."""
        if target in self.modules or target in self._parents:
            return (target,)
        local = target.partition(".")[0]
        helpers = self._helpers.get(local)
        if not helpers or local in self._runtime or local in sys.stdlib_module_names:
            return (target,)
        sibling = module_name(path.with_name(f"{local}.py"))
        if sibling in helpers:
            return (sibling,)
        # tests/conftest.py explicitly puts this directory on the search path.
        generic = f"tests.generic.{local}"
        if generic in helpers:
            return (generic,)
        return tuple(sorted(helpers))
