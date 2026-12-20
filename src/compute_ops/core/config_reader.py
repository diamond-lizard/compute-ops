"""Apply explicit overrides to inherited configuration sections.

Precedence is exactly two layers deep and no more: what the operator's file
says, and then whatever a command-line argument says over the top of it. There
is deliberately no third layer of defaults hidden in this repository, so the
operator's own file always shows the whole truth of what is in effect.
"""

import copy
from typing import TYPE_CHECKING, Any

from compute_ops.core.config_values import section

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


def apply_overrides(
    data: Mapping[str, object],
    overrides: Mapping[str, object],
) -> Mapping[str, object]:
    """Return a copy of data with each dotted-path override applied over it.

    The original is left untouched, so a caller can report on what the file
    itself said as distinct from what an argument changed.
    """
    merged: dict[str, Any] = copy.deepcopy(dict(data))
    for path, value in overrides.items():
        _assign(merged, path.split("."), value)
    return merged


def program_section(data: Mapping[str, object], name: str) -> Mapping[str, object]:
    """Return a named program-specific section, unvalidated and uninterpreted.

    The generic engine deliberately does not know what any of these settings
    mean; validating them belongs to the layer that does.
    """
    return section(data, name)


def _assign(target: dict[str, Any], parts: Sequence[str], value: object) -> None:
    """Set a value at a path of keys, creating intermediate groups as needed."""
    node = target
    for part in parts[:-1]:
        node = _descend(node, part)
    node[parts[-1]] = value


def _descend(node: dict[str, Any], part: str) -> dict[str, Any]:
    """Return the child group at a key, creating or replacing it if need be."""
    child = node.get(part)
    if not isinstance(child, dict):
        child = {}
        node[part] = child
    return child
