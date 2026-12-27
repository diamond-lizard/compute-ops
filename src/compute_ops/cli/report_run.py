#!/usr/bin/env python3
# Imported by compute_ops.cli.report once the command line has been parsed.
"""Resolve inputs, observe every configured provider once and render the result."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

import click

from compute_ops.cli.marketplace import read_inputs
from compute_ops.cli.marketplace_errors import refusals
from compute_ops.cli.report_host import live_report_host
from compute_ops.cli.report_key import pin_key_path
from compute_ops.config.state_inputs import resolve_state
from compute_ops.config.state_selection import StateOperation, StateRequest
from compute_ops.core.reports.report_billing_types import ChargeRequest
from compute_ops.core.reports.report_links import ConnectionSetup
from compute_ops.core.reports.report_output import (
    RenderOptions,
    ReportMode,
    render_report,
)
from compute_ops.core.reports.report_service import build_report
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.ssh_fingerprints import KeygenReader
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.state_root import real_root
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.cli.report_host import ReportHost
    from compute_ops.config.effective_values import Inputs
    from compute_ops.config.provider_reads import ProviderReads
    from compute_ops.core.reports.report_output import RenderedReport


@dataclass(frozen=True, slots=True, kw_only=True)
class ReportArguments:
    """Which report was asked for and the flags given with it."""

    mode: str
    config_file: Path | None
    as_json: bool
    show_all: bool = False
    charges: bool = False


def _warn(text: str) -> None:
    click.echo(text, err=True)


def _observe(
    machine: ReportHost, inputs: Inputs, asked: ReportArguments
) -> RenderedReport:
    mode = ReportMode(asked.mode)
    request = StateRequest(StateOperation(mode.value), charges=asked.charges)
    found = resolve_state(inputs, request)
    reads = cast("ProviderReads", found.reads)
    if reads.discovery_error is not None:
        raise reads.discovery_error
    root = real_root(found.state_dir)
    now = machine.now()
    days = found.charges_days
    billing = None if days is None else ChargeRequest(now=now, lookback_days=days)
    key = pin_key_path(inputs, found)
    links = None if key is None else ConnectionSetup(key, KeygenReader(machine.run))
    with machine.scopes(machine, reads, charges=asked.charges) as scopes:
        report = build_report(
            root,
            scopes,
            DEFAULT_TOOL_IDENTITY,
            show_all=asked.show_all,
            connections=links,
            charges=billing,
        )
    options = RenderOptions(
        mode=mode, as_json=asked.as_json, now=now, diagnostics=_warn
    )
    return render_report(report, options)


def run_report(
    host: Callable[[], ReportHost] | None, asked: ReportArguments
) -> RenderedReport:
    """Return the rendered report and its exit status, or raise a Click error."""
    with refusals(frozenset()):
        machine = (host or live_report_host)()
        inputs = read_inputs(machine.market, asked.config_file, {})
        try:
            return _observe(machine, inputs, asked)
        except (StateError, ValueError) as error:
            raise click.ClickException(line_safe(error)) from None
