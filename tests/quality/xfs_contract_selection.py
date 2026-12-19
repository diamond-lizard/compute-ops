"""Validate the maintained XFS manifest before building pytest arguments."""

import re

_MODULE = re.compile(r"tests/(?:[a-zA-Z0-9_]+/)*test_[a-zA-Z0-9_]+\.py")
_CASE = re.compile(r"test_[a-zA-Z0-9_]+(?:\[[^\r\n]+\])?")


def contract_selectors(
    modules: tuple[str, ...], exact: tuple[str, ...]
) -> tuple[str, ...]:
    """Append fixed exact cases without allowing them to narrow the module set."""
    base = set(modules)
    if not base or len(base) != len(modules):
        message = "Expected a non-empty, unique XFS contract module inventory"
        raise ValueError(message)
    if len(set(exact)) != len(exact):
        message = "Duplicate exact XFS contract selector"
        raise ValueError(message)
    for module in modules:
        if not _MODULE.fullmatch(module):
            message = f"Not a repository test module: {module}"
            raise ValueError(message)
    for node in exact:
        module, _, case = node.partition("::")
        if not _MODULE.fullmatch(module) or not _CASE.fullmatch(case):
            message = f"Not an exact XFS contract selector: {node}"
            raise ValueError(message)
        if module in base:
            message = f"Exact XFS contract overlaps a whole module: {node}"
            raise ValueError(message)
    return (*modules, *exact)
