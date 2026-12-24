#!/usr/bin/env python3
# Imported by compute_ops.cli.rent_run to word how one rental ended.
"""Only a ready rental succeeds; every other ending keeps the library's report."""

from typing import TYPE_CHECKING

import click

from compute_ops.api_outcomes import RentStatus
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from compute_ops.api_outcomes import Delivery, RentResult
    from compute_ops.providers.base.identity import ResourceId

_COMMAND = DEFAULT_TOOL_IDENTITY.command_name


def _qualified(ref: ResourceId) -> str:
    return f"{ref.provider}:{ref.native_id}"


def _handoff(delivery: Delivery) -> str:
    """Name what is running, how to reach it and what keeps billing."""
    facts = delivery.readiness
    if facts is None:
        message = "The rental reported ready without readiness evidence"
        raise click.ClickException(message)
    instance = _qualified(facts.instance)
    lines = [f"Rented instance {instance}: {delivery.detail}"]
    if facts.volume is not None:
        lines.append(f"Attached volume {_qualified(facts.volume)}")
    lines += [
        f"Connect: `{_COMMAND} status` shows the SSH command with the pinned key.",
        f"Charges: `{_COMMAND} status --charges`.",
        f"Stop it: `{_COMMAND} destroy-instance {instance}`.",
    ]
    if facts.volume is not None:
        lines.append("Destroying the instance does not delete the volume.")
    lines += delivery.terms_lines()
    return "\n".join(lines)


def outcome(result: RentResult) -> str:
    """Return the handoff of a ready rental, or raise with the whole report.

    Earlier rounds of a deliberate retry are printed on standard error first.
    """
    for earlier in result.earlier:
        click.echo(earlier.detail, err=True)
    if result.status is RentStatus.RENTED and result.delivery is not None:
        return _handoff(result.delivery)
    raise click.ClickException(result.detail)
