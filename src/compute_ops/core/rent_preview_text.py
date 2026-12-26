#!/usr/bin/env python3
# Word the preview a rental is agreed to: terms, warnings and earlier work.
"""The text comes from typed evidence only; no endpoint or credential appears."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.rent_report import prior_lines
from compute_ops.core.rental_selection_summary import describe
from compute_ops.providers.base.verified_account import RESTRICTED_KEY_WARNING

if TYPE_CHECKING:
    from compute_ops.core.rent_report import Prior
    from compute_ops.core.rental_selection_types import PreparedRental

CLEANUP: Final = (
    "Cleanup: a failed rental may destroy its instance and new volume, never an "
    "existing one; what is not confirmed gone can still bill"
)


def preview_text(prepared: PreparedRental, prior: Prior, *notes: str) -> str:
    """Show the exact terms, cleanup warning, earlier work and other warnings.

    The last line, after the notes, always says that a restricted API key can
    hide resources.
    """
    lines = ["About to rent:", *(f"  {line}" for line in describe(prepared))]
    lines += [f"  {CLEANUP}", *prior_lines(prior), *notes]
    return "\n".join([*lines, f"  {RESTRICTED_KEY_WARNING}"])
