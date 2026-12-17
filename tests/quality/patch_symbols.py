#!/usr/bin/env python3
# Resolve imported names and fixture annotations for make structure.
"""Follow direct aliases and unions without importing or evaluating scanned code."""

import ast
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterable

type Names = tuple[str, ...]
type Bindings = dict[str, Names]

UNKNOWN: Final = ("?",)
MONKEY: Final = "pytest.MonkeyPatch"
MOCKER: Final = "pytest_mock.MockerFixture"
_UNIONS: Final = frozenset({"typing.Optional", "typing.Union"})


def _canonical(name: str) -> str:
    """Recognise either import path for the same fixture type."""
    if name == "_pytest.monkeypatch.MonkeyPatch":
        return MONKEY
    if name == "pytest_mock.plugin.MockerFixture":
        return MOCKER
    return name


def resolve(expr: ast.expr | None, names: Bindings) -> Names:
    """Resolve qualified symbols, including either arm of a conditional target."""
    if isinstance(expr, ast.Name):
        return names.get(expr.id, UNKNOWN)
    if isinstance(expr, ast.Attribute):
        bases = resolve(expr.value, names)
        return tuple(_canonical(f"{base}.{expr.attr}") for base in bases)
    if isinstance(expr, ast.IfExp):
        left = resolve(expr.body, names)
        return tuple(sorted(set(left).union(resolve(expr.orelse, names))))
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.BitOr):
        return _members((expr.left, expr.right), names)
    if isinstance(expr, ast.Subscript):
        return _generic(expr, names)
    return _factory(expr, names)


def _factory(expr: ast.expr | None, names: Bindings) -> Names:
    if not isinstance(expr, ast.Call):
        return UNKNOWN
    factories = resolve(expr.func, names)
    is_fixture = MONKEY in factories or f"{MONKEY}.context" in factories
    return (MONKEY,) if is_fixture else UNKNOWN


def _generic(expr: ast.Subscript, names: Bindings) -> Names:
    """Unwrap only optional and union types, not arbitrary containers."""
    if _UNIONS.isdisjoint(resolve(expr.value, names)):
        return UNKNOWN
    members = expr.slice.elts if isinstance(expr.slice, ast.Tuple) else [expr.slice]
    return _members(members, names)


def _members(members: Iterable[ast.expr], names: Bindings) -> Names:
    """Keep every possible fixture type, including when None comes first."""
    symbols = {symbol for item in members for symbol in annotation(item, names)}
    return tuple(sorted(symbols))


def annotation(expr: ast.expr | None, names: Bindings) -> Names:
    """Parse forward references as expressions only in a type position."""
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        try:
            expr = ast.parse(expr.value.strip(), mode="eval").body
        except SyntaxError:
            return UNKNOWN
    return resolve(expr, names)


def bind_import(node: ast.Import | ast.ImportFrom, names: Bindings) -> None:
    """Resolve imported symbols and their local aliases."""
    if isinstance(node, ast.Import):
        for item in node.names:
            root = item.name.partition(".")[0]
            names[item.asname or root] = (item.name if item.asname else root,)
    else:
        prefix = "." * node.level
        if node.module:
            prefix += node.module + "."
        for item in node.names:
            names[item.asname or item.name] = (_canonical(prefix + item.name),)
