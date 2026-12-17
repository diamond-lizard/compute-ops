#!/usr/bin/env python3
# Static import analysis for make imports.
"""Find circular imports, including those inside functions, without importing code."""

import ast
from graphlib import CycleError, TopologicalSorter
from importlib.util import resolve_name
from typing import TYPE_CHECKING

from client_boundary import client_violations
from import_resolution import ModuleIndex, module_name

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path


def imports(path: Path, source: bytes, index: ModuleIndex) -> Iterator[str]:
    """Yield static import targets, including potential from-list submodules."""
    name = module_name(path)
    package = name if path.name == "__init__.py" else name.rpartition(".")[0]
    for node in ast.walk(ast.parse(source, filename=str(path))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            yield from from_targets(node, package, index)


def from_targets(
    node: ast.ImportFrom, package: str, index: ModuleIndex
) -> Iterator[str]:
    """Resolve each from-import against the package containing the statement."""
    base = resolve_name("." * node.level + (node.module or ""), package)
    for alias in node.names:
        yield index.from_target(base, alias.name)


def check_imports(
    root: Path,
    paths: Iterable[Path],
    runtime_roots: Iterable[str],
) -> Iterator[str]:
    """Report runtime dependencies on test code and a concrete cycle if found."""
    index = ModuleIndex(paths, runtime_roots)
    graph: dict[str, set[str]] = {}
    for name, path in index.modules.items():
        targets = imports(path, (root / path).read_bytes(), index)
        edges: set[str] = set()
        yield from resolve_edges(index, path, targets, edges)
        dependencies = edges.copy()
        for edge in edges:
            dependencies.update(initializers(index, name, edge))
        graph[name] = dependencies
        if path.is_relative_to("src"):
            yield from forbidden_edges(path, edges, index)
    yield from client_violations(graph)
    try:
        TopologicalSorter(graph).prepare()
    except CycleError as error:
        yield "Circular import: " + " -> ".join(reversed(error.args[1]))


def initializers(index: ModuleIndex, importer: str, target: str) -> Iterator[str]:
    """Include only regular packages entered from outside the importer's ancestry."""
    parent = target.rpartition(".")[0]
    while parent:
        if importer == parent or importer.startswith(f"{parent}."):
            break
        path = index.modules.get(parent)
        if path is not None and path.name == "__init__.py":
            yield parent
        parent = parent.rpartition(".")[0]


def resolve_edges(
    index: ModuleIndex,
    path: Path,
    targets: Iterable[str],
    edges: set[str],
) -> Iterator[str]:
    """Report ambiguous imports rather than inventing edges based on scan order."""
    for target in targets:
        candidates = index.candidates(path, target)
        if len(candidates) == 1:
            edges.add(candidates[0])
            continue
        files = ", ".join(str(index.modules[name]) for name in candidates)
        yield f"{path}: ambiguous test helper for {target}: {files}"


def forbidden_edges(
    path: Path, edges: Iterable[str], index: ModuleIndex
) -> Iterator[str]:
    """Keep tests and test dependencies outside the installed package."""
    for edge in sorted(edges):
        if edge.partition(".")[0] in {"tests", "pytest", "hypothesis"}:
            origin = f" ({index.modules[edge]})" if edge in index.modules else ""
            yield f"{path}: runtime import of {edge}{origin}"
