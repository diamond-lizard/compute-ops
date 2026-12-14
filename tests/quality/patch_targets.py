#!/usr/bin/env python3
# Describe statically recognised runtime substitutions for make structure.
"""Keep target identities for matching, never print supplied strings or values."""

import ast
from types import MappingProxyType
from typing import Final

from patch_bindings import MOCKER, MONKEY, UNKNOWN, Bindings, Names, resolve

_PROCESS: Final = MappingProxyType(
    {
        "setenv": "os.environ",
        "delenv": "os.environ",
        "chdir": "process.cwd",
        "syspath_prepend": "sys.path",
    },
)
_METHODS: Final = frozenset({"setattr", "delattr", "setitem", "delitem", *_PROCESS})
_PATCHES: Final = frozenset(
    f"{base}.patch{suffix}"
    for base in ("unittest.mock", "mock", MOCKER)
    for suffix in ("", ".object", ".dict", ".multiple", ".context_manager")
)


def recognised(symbol: str) -> bool:
    """Match known APIs, not unrelated methods with the same spelling."""
    base, _, method = symbol.rpartition(".")
    return symbol in _PATCHES or (base == MONKEY and method in _METHODS)


def _argument(call: ast.Call, position: int, keyword: str) -> ast.expr | None:
    """Find a target by positional index or explicit keyword."""
    if position < len(call.args):
        return call.args[position]
    return next((item.value for item in call.keywords if item.arg == keyword), None)


def _literal(node: ast.expr | None) -> str | None:
    """Accept only explicit, nonempty dotted names."""
    if (
        isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and all(component.isidentifier() for component in node.value.split("."))
    ):
        return node.value
    return None


def targets(call: ast.Call, symbol: str, names: Bindings) -> Names:
    """Resolve an object and attribute, or retain explicit uncertainty."""
    method = symbol.rpartition(".")[2]
    if method in _PROCESS:
        return (_PROCESS[method],)
    keyword = {"dict": "in_dict", "setitem": "dic", "delitem": "dic"}
    obj = _argument(call, 0, keyword.get(method, "target"))
    literal = _literal(obj)
    if literal is not None:
        return (literal,)
    bases = resolve(obj, names)
    if method in {"object", "setattr", "delattr", "context_manager"}:
        key = "name" if symbol.startswith(MONKEY) else "attribute"
        field = _literal(_argument(call, 1, key))
        if field is None:
            return UNKNOWN
        return tuple(f"{base}.{field}" for base in bases)
    return bases


def describe(call: ast.Call, symbol: str) -> str:
    """Identify the affected binding without disclosing literal arguments."""
    method = symbol.rpartition(".")[2]
    if method in _PROCESS:
        return _PROCESS[method]
    obj = _argument(call, 0, "target")
    if isinstance(obj, ast.Name):
        return obj.id
    if isinstance(obj, ast.Attribute):
        return obj.attr
    if isinstance(obj, ast.Constant):
        return "<literal target>"
    return "<computed target>"
