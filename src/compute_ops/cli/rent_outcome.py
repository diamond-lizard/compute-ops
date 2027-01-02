#!/usr/bin/env python3
# Imported by compute_ops.cli.rent_run to word how one rental ended.
"""Only a ready rental succeeds; every other ending keeps the library's report."""

import os
import sys
from contextlib import suppress
from typing import TYPE_CHECKING

import click

from compute_ops.api_outcomes import RentStatus
from compute_ops.core.stderr_line import warn_on_stderr
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from typing import TextIO

    from compute_ops.api_outcomes import Delivery, RentResult
    from compute_ops.providers.base.identity import ResourceId

_COMMAND = DEFAULT_TOOL_IDENTITY.command_name


def _qualified(ref: ResourceId) -> str:
    return f"{ref.provider}:{ref.native_id}"


def _handoff(delivery: Delivery) -> str:
    """Name what is running, how to reach it and what keeps billing."""
    facts, known, kept = delivery.readiness, delivery.instance, delivery.volume
    if facts is not None:
        instance, volume = _qualified(facts.instance), facts.volume
    elif known is not None:  # ready, but its record could not be read since
        instance = _qualified(known.target.identity)
        volume = None if kept is None else kept.target.identity
    else:
        message = "The rental reported ready without readiness evidence"
        raise click.ClickException(message)
    lines = [f"Rented instance {instance}: {delivery.detail}"]
    if volume is not None:
        lines.append(f"Attached volume {_qualified(volume)}")
    lines += [
        f"Connect: `{_COMMAND} status` shows the SSH command with the pinned key.",
        f"Charges: `{_COMMAND} status --charges`.",
        f"Stop it: `{_COMMAND} destroy-instance {instance}`.",
    ]
    if volume is not None:
        lines.append("Destroying the instance does not delete the volume.")
    lines += delivery.terms_lines()
    return "\n".join(lines)


def outcome(result: RentResult, shown: list[str]) -> str:
    """Return the handoff of a ready rental, or raise with the whole report.

    Earlier rounds of a deliberate retry are printed on standard error first and
    added to ``shown``.
    """
    for earlier in result.earlier:
        shown.append(earlier.detail)
        warn_on_stderr(earlier.detail)  # a lost line must not lose the result
    if result.status is RentStatus.RENTED and result.delivery is not None:
        return _handoff(result.delivery)
    raise click.ClickException(result.detail)


def emit(text: str, stream: TextIO | None = None) -> None:
    """Print the result; where standard output cannot take it, fail and say it.

    The text then goes to standard error, so that a rented instance stays named.
    A refused standard output is then pointed at the null device: its buffer
    still holds the text, and failing again at exit would replace the status.
    """
    if (stream or sys.stdout) is not None:
        with suppress(OSError, ValueError):
            click.echo(text, file=stream)
            return
    warn_on_stderr(f"The result could not be written to standard output:\n{text}")
    if stream is None and sys.stdout is not None:
        with suppress(OSError, ValueError):
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    raise click.exceptions.Exit(1)
