#!/usr/bin/env python3
# Declare the caller-supplied ports of a recovery assessment; never run.
"""Scopes only read; the answer port has no advance form of consent."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from compute_ops.core.state.operation_probe import probe

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.recovery.assess_prompt import FindingsPrompt
    from compute_ops.core.reports.inventory_results import Scope
    from compute_ops.core.state.operation_probe import LockProbe
    from compute_ops.core.tool_identity import ToolIdentity


class FindingsPrompter(Protocol):
    """Ask an operator now; called with no writer, guard or database held."""

    def findings(self, prompt: FindingsPrompt) -> bool | None:
        """Return exactly ``True`` to accept; None when nobody answers."""
        ...


@dataclass(frozen=True, slots=True, kw_only=True)
class AssessPorts:
    """Configured provider scopes, the answer port, a clock and tool identity.

    ``config_file`` is the explicitly selected config, repeated in next steps.
    """

    scopes: tuple[Scope, ...]
    confirm: FindingsPrompter
    clock: Callable[[], int]
    tool: ToolIdentity
    config_file: Path | None = None
    probe_lock: LockProbe = probe
