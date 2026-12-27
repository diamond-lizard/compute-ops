#!/usr/bin/env python3
# Imported by compute_ops.cli.resource_action_records once arguments are parsed.
"""Record one existing labelled resource after an interactive answer."""

from typing import TYPE_CHECKING

import click

from compute_ops.api_inputs import AdoptRequest
from compute_ops.cli.action_binding import bind_absent_state
from compute_ops.cli.real_state import located
from compute_ops.cli.resource_action_run import loaded, opened, reported, settings
from compute_ops.config.state_selection import StateOperation
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.lifecycle import adopt
from compute_ops.types import ResourceId, ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.api_outcomes import AdoptionResult
    from compute_ops.cli.resource_action_host import ResourceHost


def _summary(request: AdoptRequest, result: AdoptionResult) -> list[str]:
    command = DEFAULT_TOOL_IDENTITY.command_name
    kind, target = request.kind.value, request.qualified
    lines = [f"Recorded {kind} {target} ({result.disposition.value})."]
    if result.gaps:
        lines.append(f"Missing evidence: {', '.join(result.gaps)}.")
    for volume in result.volumes:
        name = f"{volume.provider}:{volume.native_id}"
        lines.append(
            f"Volume {name} is kept and keeps billing; no further delete is sent for "
            f"it automatically. To delete it, run `{command} destroy-volume {name}`."
        )
    if request.kind is ResourceKind.INSTANCE:
        lines.append(f"To connect, run `{command} record-host-key {target}`.")
    lines.append(f"Inspect charges with `{command} status --all --charges`.")
    if result.recovery_pending:
        lines.append(f"Recovery stays active; run `{command} restore-state --resume`.")
    return lines


def run_adopt(
    host: Callable[[], ResourceHost] | None,
    kind: str,
    ref: tuple[str, str],
    config_file: Path | None,
) -> None:
    """Adopt the named resource and report what remains unknown."""
    request = AdoptRequest(ResourceKind(kind), ResourceId(*ref))
    with reported():
        machine, inputs = loaded(host, config_file)
        chosen = settings(inputs, StateOperation.ADOPT, ref[0])
        with opened(machine, located(chosen), ref[0]) as session:
            consent = machine.session.confirmation
            bind_absent_state(session, consent, chosen.state_dir)
            result = adopt(session, request, machine.session.confirmation)
    click.echo("\n".join(_summary(request, result)))
