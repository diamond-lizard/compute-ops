#!/usr/bin/env python3
# Describe unfinished operations and leftover pin files for the reconcile report.
"""Operations and pin files are named by qualified identifiers, never by number."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId


@dataclass(frozen=True)
class OperationView:
    """One unfinished operation, with the identifiers it is known to touch."""

    op_id: str
    stage: str
    provider: str
    attempts: tuple[str, ...]
    targets: tuple[str, ...]


@dataclass(frozen=True)
class OrphanedKey:
    """A pin file with no live instance record behind it, named by its slot file."""

    name: str
    instance: ResourceId | None


def operation_entry(view: OperationView) -> dict[str, object]:
    """Return one operation as structured output carries it."""
    return {
        "operation": view.op_id,
        "stage": view.stage,
        "provider": view.provider,
        "attempts": list(view.attempts),
        "targets": list(view.targets),
    }


def describe_key(key: OrphanedKey) -> str:
    """Return one line naming the pin file and, where recorded, its instance."""
    owner = "no slot record" if key.instance is None else qualified(key.instance)
    return f"{owner} (pin file {key.name})"
