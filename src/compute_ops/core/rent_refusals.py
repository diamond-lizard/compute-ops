#!/usr/bin/env python3
# Imported by rent admission: why a rental is refused after consent was given.
"""Every refusal here comes before anything is sent."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.rent_stop import with_prior
from compute_ops.core.rent_types import RentResult, Status
from compute_ops.core.rental_charge_choice import UnacknowledgedError, confirm
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.rent_preview import Preview
    from compute_ops.core.rent_returned import Checked
    from compute_ops.core.rental_charge_review import Assessment
    from compute_ops.core.state.exposure import ExposureReview, ExposureScope


def stale(why: str) -> RentResult:
    """Refuse for a fresh preview, saying why."""
    text = f"{why}; nothing was sent. Run it again for a fresh preview."
    return RentResult(Status.STALE, text)


def review(
    found: Assessment, seen: Preview, acknowledged: ExposureScope | None
) -> ExposureReview | RentResult | None:
    """Require the exposure acknowledged for the preview still to be the whole."""
    try:
        return confirm(found, seen.assessment.scope, acknowledged)
    except UnacknowledgedError as error:
        return RentResult(Status.CHARGES, str(error))
    except StateError as error:
        return stale(str(error))


def listing_refusal(found: Checked, seen: Preview) -> RentResult | None:
    """Refuse on a stop, or on an instance without a record which was not shown.

    ``found`` comes from a fresh listing. A shown instance which is no longer
    listed does not matter.
    """
    if found.stops:
        return with_prior(Status.BLOCKED, "\n".join(found.stops), seen.prior)
    if new := found.shown - seen.shown:
        names = ", ".join(sorted(map(qualified, new)))
        return stale(f"The listing now also shows {names} without a local record")
    return None
