#!/usr/bin/env python3
# Keep credential acquisition outside the provider client with make imports.
"""Check the resolved import graph, not the spelling of a particular import."""

from collections import deque
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

_CLIENT: Final = "compute_ops.providers.vast.vast_client"
_FORBIDDEN: Final = frozenset(
    {
        "compute_ops.providers.vast.credentials",
        "compute_ops.core.command_runner",
        "subprocess",
    }
)


def client_violations(graph: Mapping[str, set[str]]) -> Iterator[str]:
    """Report a shortest path from the client or its package to command access."""
    if _CLIENT not in graph:
        return
    package = _CLIENT.rpartition(".")[0]
    pending: deque[tuple[str, ...]] = deque([(_CLIENT,), (package,)])
    visited: set[str] = set()
    while pending:
        path = pending.popleft()
        name = path[-1]
        if name in visited:
            continue
        visited.add(name)
        if name in _FORBIDDEN:
            route = " -> ".join(path)
            yield f"Client must receive credentials, not acquire them: {route}"
            continue
        if name in graph:
            pending.extend((*path, edge) for edge in sorted(graph[name]))
