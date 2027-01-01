#!/usr/bin/env python3
# Word the preview a rental is agreed to: terms, warnings and earlier work.
"""The text comes from typed evidence only; no endpoint or credential appears."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.confirmation import ConfirmationRequiredError
from compute_ops.core.rent_prior_report import prior_lines
from compute_ops.core.rental_selection_summary import describe
from compute_ops.core.rental_selection_types import Refusal, SelectionError

if TYPE_CHECKING:
    from compute_ops.core.rent_report import Prior
    from compute_ops.core.rental_selection_types import PreparedRental

CLEANUP: Final = (
    "Cleanup: a failed rental may destroy its instance and new volume, never an "
    "existing one; what is not confirmed gone can still bill"
)


def unasked(error: Exception) -> Exception:
    """Keep a refusal; word a question which could not be shown or answered."""
    if isinstance(error, ConfirmationRequiredError):
        return error
    message = (
        "The rental terms could not be shown or answered "
        f"({str(error) or type(error).__name__}), so nothing was sent for a new rental"
    )
    return SelectionError(Refusal.INPUT, message)


def preview_text(prepared: PreparedRental, prior: Prior, *notes: str) -> str:
    """Show the exact terms, cleanup warning, earlier work and other warnings."""
    lines = ["About to rent:", *(f"  {line}" for line in describe(prepared))]
    lines += [f"  {CLEANUP}", *prior_lines(prior), *notes]
    return "\n".join(lines)
