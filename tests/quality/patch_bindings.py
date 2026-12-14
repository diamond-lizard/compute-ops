#!/usr/bin/env python3
# Resolve common substitution aliases for make structure without importing code.
"""Track simple lexical bindings, not arbitrary control flow or dynamic exports."""

import ast
from typing import Final

from patch_symbols import (
    MOCKER,
    MONKEY,
    UNKNOWN,
    Bindings,
    Names,
    annotation,
    bind_import,
    resolve,
)

_MOCKERS: Final = frozenset(
    {"mocker", "class_mocker", "module_mocker", "package_mocker", "session_mocker"}
)


def _parameter(arg: ast.arg, names: Bindings) -> Names:
    """Keep both sources of fixture identity without duplicating a patch site."""
    types = annotation(arg.annotation, names) if arg.annotation is not None else UNKNOWN
    monkey = arg.arg == "monkeypatch" or MONKEY in types
    mocker = arg.arg in _MOCKERS or MOCKER in types
    if monkey and mocker:
        return (MONKEY, MOCKER)
    if monkey:
        return (MONKEY,)
    if mocker:
        return (MOCKER,)
    return UNKNOWN


def parameters(args: ast.arguments, names: Bindings) -> Bindings:
    """Shadow inherited names only inside the new callable."""
    local = names.copy()
    for arg in (*args.posonlyargs, *args.args, *args.kwonlyargs):
        local[arg.arg] = _parameter(arg, names)
    for extra in (args.vararg, args.kwarg):
        if extra is not None:
            local[extra.arg] = UNKNOWN
    return local


def bind(node: ast.AST, names: Bindings) -> None:
    """Record imports, simple aliases and context-managed patch objects."""
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        bind_import(node, names)
    elif isinstance(node, ast.TypeAlias):
        names[node.name.id] = annotation(node.value, names)
    elif isinstance(node, ast.Assign):
        _assign(node, names)
    elif isinstance(node, ast.AnnAssign):
        if isinstance(node.target, ast.Name) and node.value is not None:
            names[node.target.id] = _annotated(node, names)
    elif isinstance(node, ast.NamedExpr):
        names[node.target.id] = resolve(node.value, names)
    elif isinstance(node, ast.withitem) and isinstance(node.optional_vars, ast.Name):
        names[node.optional_vars.id] = resolve(node.context_expr, names)


def _annotated(node: ast.AnnAssign, names: Bindings) -> Names:
    if "typing.TypeAlias" in resolve(node.annotation, names):
        return annotation(node.value, names)
    return resolve(node.value, names)


def _assign(node: ast.Assign, names: Bindings) -> None:
    """Resolve every right-hand name before rebinding any target, including swaps."""
    if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        names[node.targets[0].id] = resolve(node.value, names)
        return
    pending: Bindings = {}
    for target in node.targets:
        _unpack(target, node.value, names, pending)
    names.update(pending)


def _unpack(
    target: ast.expr, value: ast.expr, names: Bindings, pending: Bindings
) -> None:
    if isinstance(target, ast.Name):
        pending[target.id] = resolve(value, names)
    elif (
        isinstance(target, (ast.Tuple, ast.List))
        and isinstance(value, (ast.Tuple, ast.List))
        and len(target.elts) == len(value.elts)
    ):
        for child, item in zip(target.elts, value.elts, strict=True):
            _unpack(child, item, names, pending)
