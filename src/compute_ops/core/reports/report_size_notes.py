#!/usr/bin/env python3
# Say where a volume's listed size differs from the size its rental bought.
"""Only a recorded volume with accepted terms and a listed size can differ."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.state.terms import VolumeTerms
from compute_ops.providers.base.provider_inventory import VolumeInfo

if TYPE_CHECKING:
    from compute_ops.core.reports.report_types import Report, ReportRow


def size_difference(row: ReportRow) -> tuple[int, int] | None:
    """Return the size bought and the size listed now, if both exist and differ."""
    quote, info = row.terms, row.observation
    if quote is None or not isinstance(quote.terms, VolumeTerms):
        return None
    if not isinstance(info, VolumeInfo) or info.size_gb is None:
        return None
    bought = quote.terms.requested_gb
    return None if info.size_gb == bought else (bought, info.size_gb)


def size_object(row: ReportRow) -> dict[str, int] | None:
    """Return both sizes as JSON, or null when there is no difference to warn of."""
    found = size_difference(row)
    return None if found is None else {"bought_gb": found[0], "listed_now_gb": found[1]}


def size_notes_section(report: Report) -> str:
    """List each recorded volume listed with a size other than the one bought."""
    lines = []
    for row in report.resources:
        found = size_difference(row)
        if found is not None:
            lines.append(
                f"- {qualified(row.ref)}: warning: listed with {found[1]} GiB now, "
                f"not the {found[0]} GiB bought"
            )
    return "## Changed sizes\n\n" + "\n".join(lines) if lines else ""
