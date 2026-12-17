#!/usr/bin/env python3
# Locate substitution sites for make structure in a single static traversal.
"""Inspect expressions in lexical context without executing scanned modules."""

import ast
import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING

from patch_bindings import bind, parameters
from patch_symbols import UNKNOWN, Bindings, Names, resolve
from patch_targets import describe, recognised, targets

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

type Definition = ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef


@dataclass(frozen=True, slots=True)
class Site:
    """An exact substitution, independent of line numbers and unrelated edits."""

    path: str
    scope: str
    mechanism: str
    targets: Names
    digest: str


@dataclass(frozen=True, slots=True)
class Scope:
    """Keep the nearest definition for the digest and its full lexical name."""

    path: str
    name: str = ""
    owner: Definition | None = None

    def site(self, call: ast.Call, symbol: str, objects: Names) -> Site:
        """Fingerprint the definition and selected call, excluding source positions."""
        body = ast.unparse(self.owner) if self.owner is not None else ""
        syntax = body + "\n" + ast.unparse(call)
        digest = hashlib.sha256(syntax.encode()).hexdigest()
        return Site(self.path, self.name or "<module>", symbol, objects, digest)


type Finding = tuple[int, Site, str]


def sites(path: Path, source: bytes) -> Iterator[Finding]:
    """Parse even files exempt from unrelated physical limits."""
    tree = ast.parse(source, filename=str(path))
    yield from _walk(tree, {}, Scope(path.as_posix()))


def _definition(node: Definition, names: Bindings, scope: Scope) -> Iterator[Finding]:
    """Resolve decorators outside the parameter scope; keep helper aliases local."""
    name = f"{scope.name}.{node.name}" if scope.name else node.name
    child = Scope(scope.path, name, node)
    for decorator in node.decorator_list:
        yield from _walk(decorator, names, child)
    if isinstance(node, ast.ClassDef):
        local = names.copy()
        for base in node.bases:
            yield from _walk(base, names, child)
    else:
        yield from _walk(node.args, names, child)
        local = parameters(node.args, names)
    names[node.name] = UNKNOWN
    for statement in node.body:
        yield from _walk(statement, local, child)


def _walk(node: ast.AST, names: Bindings, scope: Scope) -> Iterator[Finding]:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        yield from _definition(node, names, scope)
        return
    if isinstance(node, ast.Call):
        yield from _calls(node, names, scope)
    if isinstance(node, ast.Lambda):
        names = parameters(node.args, names)
    for child in ast.iter_child_nodes(node):
        yield from _walk(child, names, scope)
    bind(node, names)


def _calls(call: ast.Call, names: Bindings, scope: Scope) -> Iterator[Finding]:
    for symbol in resolve(call.func, names):
        if recognised(symbol):
            site = scope.site(call, symbol, targets(call, symbol, names))
            yield call.lineno, site, describe(call, symbol)
