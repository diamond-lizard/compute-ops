#!/usr/bin/env python3
# Resolve common substitution aliases for make structure without importing code.
"""Track simple lexical bindings, not arbitrary control flow or dynamic exports."""

import ast
from typing import Final

type Names = tuple[str, ...]
type Bindings = dict[str, Names]

UNKNOWN: Final = ("?",)
MONKEY: Final = "pytest.MonkeyPatch"
MOCKER: Final = "pytest_mock.MockerFixture"
_MOCKERS: Final = frozenset(
    {"mocker", "class_mocker", "module_mocker", "package_mocker", "session_mocker"}
)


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
    if isinstance(expr, ast.Call):
        factories = resolve(expr.func, names)
        if MONKEY in factories or f"{MONKEY}.context" in factories:
            return (MONKEY,)
    return UNKNOWN


def _parameter(arg: ast.arg, names: Bindings) -> Names:
    """Identify conventional fixture names and annotated helper parameters."""
    annotation = arg.annotation
    if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
        first, dot, tail = annotation.value.partition(".")
        types = tuple(_canonical(b + dot + tail) for b in names.get(first, UNKNOWN))
    else:
        types = resolve(annotation, names)
    if arg.arg == "monkeypatch" or MONKEY in types:
        return (MONKEY,)
    if arg.arg in _MOCKERS or MOCKER in types:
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
    if isinstance(node, ast.Import):
        for item in node.names:
            root = item.name.partition(".")[0]
            names[item.asname or root] = (item.name if item.asname else root,)
    elif isinstance(node, ast.ImportFrom):
        prefix = "." * node.level
        if node.module:
            prefix += node.module + "."
        for item in node.names:
            names[item.asname or item.name] = (_canonical(prefix + item.name),)
    elif isinstance(node, ast.Assign):
        values = resolve(node.value, names)
        for target in node.targets:
            assign(target, values, names)
    elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)):
        assign(node.target, resolve(node.value, names), names)
    elif isinstance(node, ast.withitem):
        assign(node.optional_vars, resolve(node.context_expr, names), names)


def assign(target: ast.expr | None, values: Names, names: Bindings) -> None:
    """Bind only plain local names, never overwrite a receiver on attribute writes."""
    if isinstance(target, ast.Name):
        names[target.id] = values
