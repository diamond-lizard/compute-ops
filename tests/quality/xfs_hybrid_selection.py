"""Derive the XFS subset from an observed offline inventory."""

import hashlib
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

_NODE = re.compile(r"tests/(?:[a-zA-Z0-9_]+/)*test_[a-zA-Z0-9_]+\.py::[^\r\n]+")


def validate_inventory(nodes: Sequence[str]) -> None:
    """Require a non-empty, unique list of rooted test IDs."""
    if not nodes or len(set(nodes)) != len(nodes):
        message = "Offline inventory is empty or contains duplicate IDs"
        raise ValueError(message)
    if unknown := [node for node in nodes if not _NODE.fullmatch(node)]:
        message = f"Offline ID is not a rooted test case: {unknown[0]}"
        raise ValueError(message)


def matches(selector: str, node: str) -> bool:
    """Match a whole module, a fixed case, or a function and its variants."""
    module, _, case = selector.partition("::")
    if not case:
        return node.partition("::")[0] == module
    if node == selector:
        return True
    return "[" not in case and node.startswith(f"{selector}[")


def derive(nodes: Sequence[str], selectors: Sequence[str]) -> list[str]:
    """Return matching IDs in inventory order; every selector must match."""
    stale = [s for s in selectors if not any(matches(s, node) for node in nodes)]
    if stale:
        message = f"Reviewed selectors match no offline case: {', '.join(stale)}"
        raise ValueError(message)
    return [n for n in nodes if any(matches(s, n) for s in selectors)]


def digest(nodes: Sequence[str]) -> str:
    """Fingerprint an inventory independently of collection order."""
    return hashlib.sha256("\n".join(sorted(nodes)).encode()).hexdigest()
