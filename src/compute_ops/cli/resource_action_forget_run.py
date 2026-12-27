#!/usr/bin/env python3
# Imported by compute_ops.cli.resource_action_forget once arguments are parsed.
"""Forget a proven-absent resource, or release an attempt from its own provider."""

from dataclasses import replace
from typing import TYPE_CHECKING, cast

import click

from compute_ops.api_interaction import Waiting
from compute_ops.cli.real_state import located
from compute_ops.cli.resource_action_run import loaded, opened, reported, settings
from compute_ops.config.local_inputs import local_state_dir
from compute_ops.config.state_selection import StateOperation
from compute_ops.core.forget_outcome_text import only_leftovers
from compute_ops.core.state.attempt_settlement import stored_provider
from compute_ops.core.state.state_root import real_root
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.lifecycle import forget, settle_attempt
from compute_ops.types import ResourceId, ResourceKind, Target

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.cli.resource_action_host import ResourceHost

LOCK_POLL_SECONDS = 1.0
"""Pause between tries for the state lock after the operator has answered."""


def forget_resource(
    host: Callable[[], ResourceHost] | None,
    kind: str,
    ref: tuple[str, str],
    config_file: Path | None,
    *,
    force: bool = False,
) -> None:
    """Forget the records of one resource, absent unless ``force`` is given."""
    target = Target(ResourceId(*ref), ResourceKind(kind))
    with reported():
        machine, inputs = loaded(host, config_file)
        found = located(settings(inputs, StateOperation(f"forget-{kind}"), ref[0]))
        with opened(machine, found, ref[0]) as session:
            consent = machine.session.confirmation
            lines = forget(session, target, consent, force=force)
    head = f"Forgot what was recorded about {kind} {target.qualified}:"
    if only_leftovers(lines, target.qualified):
        head = (
            f"No record of {kind} {target.qualified} was found. Finished these "
            "interrupted host-key removals:"
        )
    click.echo(head)
    for line in lines:
        click.echo(f"  - {line}")


def forget_attempt(
    host: Callable[[], ResourceHost] | None,
    attempt_id: str,
    config_file: Path | None,
) -> None:
    """Release one attempt through the provider its stored record names."""
    with reported():
        machine, inputs = loaded(host, config_file)
        root = real_root(local_state_dir(inputs))
        provider = stored_provider(root, attempt_id)
        if provider != "vast":
            message = "The stored attempt names an unsupported provider"
            raise click.ClickException(message)
        chosen = settings(inputs, StateOperation.FORGET_ATTEMPT, provider)
        found = replace(chosen, state_dir=root)
        wait = cast("int", found.lock_wait_seconds)
        waiting = Waiting(wait, LOCK_POLL_SECONDS, sleep=machine.sleep)
        with opened(machine, found, provider) as session:
            consent = machine.session.confirmation
            settle_attempt(session, attempt_id, consent, waiting)
    command = DEFAULT_TOOL_IDENTITY.command_name
    click.echo(
        f"Released rental attempt {attempt_id}. Nothing was destroyed, and its "
        f"request may still succeed later and bill; check `{command} status --all`."
    )
