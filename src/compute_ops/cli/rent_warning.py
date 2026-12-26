#!/usr/bin/env python3
# Imported by compute_ops.cli.rent_run before the rental is prepared.
"""Warn about live tool-labelled resources this state area does not record."""

from functools import partial
from typing import TYPE_CHECKING

import click

from compute_ops.core.reports.inventory_results import Coverage
from compute_ops.core.reports.report_output import warn_unrecorded
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.damaged_record import UnreadableRecordError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.reports import build_report
from compute_ops.types import StateError

if TYPE_CHECKING:
    from compute_ops.api import VastSession
    from compute_ops.core.reports.report_types import Report

_UNREAD_VOLUMES = (
    "Could not check for unrecorded volumes: the volume list could not be read. "
    "One may exist and be billing; check the provider's console."
)


def _volumes_unread(report: Report) -> bool:
    """Tell whether no volume list was read, alone or with its whole provider."""
    return any(
        item.coverage is Coverage.FAILED and item.kind in (ResourceKind.VOLUME, None)
        for item in report.provider_errors
    )


def warn_before_rent(session: VastSession) -> None:
    """Read the inventory once and change nothing.

    Partial listings still warn about what they showed, and a volume list which
    could not be read is said. When local state cannot be read consistently,
    that is said and the rental's own guards decide. Only a record which cannot
    be decoded stops the rental here, as no later guard may read it.
    """
    try:
        report = build_report(session)
    except UnreadableRecordError:
        raise
    except StateError as error:
        message = f"Could not check for unrecorded resources: {line_safe(error)}"
        click.echo(message, err=True)
        return
    warn_unrecorded(report, partial(click.echo, err=True))
    if _volumes_unread(report):
        click.echo(_UNREAD_VOLUMES, err=True)
