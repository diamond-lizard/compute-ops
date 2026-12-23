#!/usr/bin/env python3
# Imported by compute_ops.cli.rent_run before the rental is prepared.
"""Warn about live tool-labelled resources this state area does not record."""

from functools import partial
from typing import TYPE_CHECKING

import click

from compute_ops.core.reports.report_output import warn_unrecorded
from compute_ops.core.reports.report_text import line_safe
from compute_ops.reports import build_report
from compute_ops.types import StateError

if TYPE_CHECKING:
    from compute_ops.api import VastSession


def warn_before_rent(session: VastSession) -> None:
    """Read the inventory once; change nothing and never stop the rental.

    Partial listings still warn about what they showed. When local state cannot
    be read consistently, that is said and the rental's own guards decide.
    """
    try:
        report = build_report(session)
    except StateError as error:
        message = f"Could not check for unrecorded resources: {line_safe(error)}"
        click.echo(message, err=True)
        return
    warn_unrecorded(report, partial(click.echo, err=True))
