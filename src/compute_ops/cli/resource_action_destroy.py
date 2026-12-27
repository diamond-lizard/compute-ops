#!/usr/bin/env python3
# Imported by compute_ops.cli.resource_action once arguments have been parsed.
"""Destroy one target; settings supply a budget only for a new deletion."""

from dataclasses import dataclass, replace
from functools import partial
from typing import TYPE_CHECKING

import click

from compute_ops.cli.real_state import located
from compute_ops.cli.resource_action_destroy_report import (
    destroy_reporting,
    destroyed,
)
from compute_ops.cli.resource_action_run import loaded, opened, reported, settings
from compute_ops.config.operation_fields import cleanup_budget
from compute_ops.config.state_selection import StateOperation
from compute_ops.core.state.awaited_absence import awaits_absence
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.deletions import pending_for
from compute_ops.core.state.installation import installation
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.lifecycle import DeleteBudget, DestroyPolicy
from compute_ops.types import ResourceId, ResourceKind, Target

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.cli.resource_action_host import ResourceHost
    from compute_ops.config.effective_values import Inputs


@dataclass(frozen=True, slots=True)
class DestroyArguments:
    """The parsed command line of one destroy invocation."""

    kind: str
    target: tuple[str, str]
    config_file: Path | None
    yes: bool


def _budget_can_wait(root: Path, target: Target) -> bool:
    """Say whether this may need no new budget, reading only.

    A pending deletion keeps its own, and an acknowledged instance delete may
    only need closing; one still listed asks for the budget after the preview.
    """
    probe = TargetCheck(target.identity, target.kind, Presence.UNKNOWN)
    with installation(root) as tree, snapshot(tree) as db:
        return pending_for(db, probe) is not None or awaits_absence(db, probe)


def _new_budget(inputs: Inputs) -> DeleteBudget:
    """Read the configured budget of a new deletion."""
    found = cleanup_budget(inputs)
    return DeleteBudget(found.attempts, found.wait_seconds)


def run_destroy(
    host: Callable[[], ResourceHost] | None, asked: DestroyArguments
) -> None:
    """Destroy the named target once agreed, or raise a Click error."""
    provider = asked.target[0]
    target = Target(ResourceId(*asked.target), ResourceKind(asked.kind))
    operation = StateOperation(f"destroy-{asked.kind}")
    with reported():
        machine, inputs = loaded(host, asked.config_file)
        found = located(settings(inputs, operation, provider, saved_budget=True))
        if not _budget_can_wait(found.state_dir, target):
            _new_budget(inputs)
        budget = partial(_new_budget, inputs)
        policy = DestroyPolicy(budget, sleep=machine.sleep)
        consent = replace(machine.session.confirmation, given_in_advance=asked.yes)
        with opened(machine, found, provider) as session:
            unsent = destroy_reporting(session, target, consent, policy)
    click.echo(destroyed(target, DEFAULT_TOOL_IDENTITY.command_name, unsent=unsent))
