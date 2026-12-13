#!/usr/bin/env python3
# Static import analysis for make imports.
"""Find circular imports, including those inside functions, without importing code."""

import ast
from collections.abc import Iterable, Iterator, Mapping
from graphlib import CycleError, TopologicalSorter
from importlib.util import resolve_name
from pathlib import Path


def module_name(path: Path) -> str:
    """Resolve checkout paths to module names, treating initializers as packages."""
    relative = path.relative_to("src") if path.is_relative_to("src") else path
    stem = relative.parent if path.name == "__init__.py" else relative.with_suffix("")
    return ".".join(stem.parts)


def imports(path: Path, source: bytes) -> Iterator[str]:
    """Yield static import targets, including potential from-list submodules."""
    name = module_name(path)
    package = name if path.name == "__init__.py" else name.rpartition(".")[0]
    for node in ast.walk(ast.parse(source, filename=str(path))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            yield from from_targets(node, package)


def from_targets(node: ast.ImportFrom, package: str) -> Iterator[str]:
    """Resolve each from-import against the package containing the statement."""
    base = resolve_name("." * node.level + (node.module or ""), package)
    for alias in node.names:
        yield f"{base}.{alias.name}"


def dependency(target: str, modules: Mapping[str, Path], path: Path) -> str:
    """Map symbols to their modules and bare test helpers to their checkout paths."""
    if target in modules:
        return target
    parent = target.rpartition(".")[0]
    if parent in modules:
        return parent
    local = target.partition(".")[0]
    if path.is_relative_to("tests"):
        sibling = module_name(path.with_name(f"{local}.py"))
        if sibling in modules:
            return sibling
    for prefix in ("tests.generic", "tests"):
        candidate = f"{prefix}.{local}"
        if candidate in modules:
            return candidate
    return target


def check_imports(root: Path, paths: Iterable[Path]) -> Iterator[str]:
    """Report runtime dependencies on test code and a concrete cycle if found."""
    modules = {module_name(path): path for path in paths}
    graph: dict[str, set[str]] = {}
    for name, path in modules.items():
        targets = imports(path, (root / path).read_bytes())
        edges = {dependency(target, modules, path) for target in targets}
        graph[name] = edges.intersection(modules)
        if path.is_relative_to("src"):
            yield from forbidden_edges(path, edges)
    try:
        TopologicalSorter(graph).prepare()
    except CycleError as error:
        yield "Circular import: " + " -> ".join(reversed(error.args[1]))


def forbidden_edges(path: Path, edges: Iterable[str]) -> Iterator[str]:
    """Keep tests and test dependencies outside the installed package."""
    for edge in sorted(edges):
        if edge.partition(".")[0] in {"tests", "pytest", "hypothesis"}:
            yield f"{path}: runtime import of {edge}"
