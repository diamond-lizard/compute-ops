#!/usr/bin/env python3
# Imported by compute_ops.cli.resource_action_records once arguments are parsed.
"""Ask for independently obtained fingerprints, then pin through the library."""

import re
import tempfile
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

import click

from compute_ops.api_inputs import HostKeyTools, KeygenReader, RecordRequest
from compute_ops.cli.real_state import located
from compute_ops.cli.resource_action_keyscan import scanned_key
from compute_ops.cli.resource_action_run import loaded, opened, reported, settings
from compute_ops.config.state_selection import StateOperation
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.lifecycle import record_host_key
from compute_ops.types import ResourceId

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.api_interaction import Asker
    from compute_ops.api_outcomes import RecordOutcome
    from compute_ops.cli.resource_action_host import ResourceHost

_FINGERPRINT = re.compile(r"SHA256:[A-Za-z0-9+/]{43}")


def _asked(ask: Asker, prompt: str) -> str:
    try:
        answer = ask(prompt).strip()
    except EOFError:
        message = "A fingerprint must be typed at a terminal; nothing was recorded"
        raise click.ClickException(message) from None
    if answer and not _FINGERPRINT.fullmatch(answer):
        message = "Not a SHA256 fingerprint; nothing was recorded"
        raise click.ClickException(message)
    return answer


def _request(ask: Asker, instance: ResourceId) -> RecordRequest:
    name = f"{instance.provider}:{instance.native_id}"
    expected = _asked(ask, f"Independently verified fingerprint of {name}: ")
    if not expected:
        message = "No fingerprint was given; nothing was recorded"
        raise click.ClickException(message)
    old = "Fingerprint of the recorded key this moves or replaces (Enter if none): "
    return RecordRequest(instance, expected, _asked(ask, old) or None)


def _summary(name: str, outcome: RecordOutcome) -> list[str]:
    command = DEFAULT_TOOL_IDENTITY.command_name
    recorded = f"Recorded host key {outcome.expected} for {name} at {outcome.endpoint}"
    lines = [
        f"{recorded} ({outcome.kind.value}).",
        f"Show connection details with `{command} status`.",
    ]
    if outcome.recovery_pending:
        lines.append(f"Recovery stays active; run `{command} restore-state --resume`.")
    return lines


def run_record(
    host: Callable[[], ResourceHost] | None,
    ref: tuple[str, str],
    config_file: Path | None,
) -> None:
    """Record one verified host key and report where it applies."""
    instance = ResourceId(*ref)
    with reported():
        machine, inputs = loaded(host, config_file)
        found = located(settings(inputs, StateOperation.RECORD_HOST_KEY, ref[0]))
        consent = machine.session.confirmation
        request = _request(consent.ask, instance)
        with (
            tempfile.TemporaryDirectory(prefix="keys-", dir=machine.scratch) as area,
            opened(machine, found, ref[0]) as session,
        ):
            observe = partial(scanned_key, machine.run)
            tools = HostKeyTools(observe, KeygenReader(machine.run), Path(area))
            outcome = record_host_key(session, request, tools, consent)
    click.echo("\n".join(_summary(":".join(ref), outcome)))
