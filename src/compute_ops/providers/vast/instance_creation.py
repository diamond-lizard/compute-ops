"""Creating an instance with its attempt recorded before the call is made.

Creating one costs money the moment it succeeds, so the exact accepted terms are
recorded first, under an identifier that also goes into the instance's label. If
contact is then lost, the account itself can be asked what exists under that
label.

What is never done here is send a second create because the first outcome was
unclear, whatever its status. Any create that did not plainly succeed is
rechecked once by exact label: one exact match is adopted, and anything else
leaves the attempt recorded as unclear for the operator to resolve.
"""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_text
from compute_ops.providers.vast.adoption import adopted_instance_id
from compute_ops.providers.vast.creation_recheck import recheck
from compute_ops.providers.vast.offer_validation import OfferGoneError, is_offer_gone
from compute_ops.providers.vast.vast_errors import ApiStatusError, VastApiError
from compute_ops.providers.vast.vast_instances import create_instance

if TYPE_CHECKING:
    from collections.abc import Mapping

    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.vast.vast_client import VastClient


def create_labelled_instance(
    client: VastClient,
    run: RentalRun,
    offer_id: int,
    shape: Mapping[str, object],
) -> Resource:
    """Create one instance from a named offer, carefully and once only.

    The label is this attempt's own, so whatever is created can be found again
    on vast.ai even if nothing about the outcome ever reached this machine.
    """
    label = run.attempt.label
    try:
        created = native_text(
            create_instance(client, offer_id, {**shape, "label": label})
        )
    except VastApiError as error:
        return run.confirm(unresolved(client, run, offer_id, error))
    return run.confirm(created)


def unresolved(
    client: VastClient,
    run: RentalRun,
    offer_id: int,
    error: VastApiError,
) -> str:
    """Return the one instance the label names, or report the unclear failure."""
    found = recheck(run, lambda: adopted_instance_id(client, run.attempt.label))
    if found is not None:
        return found
    if isinstance(error, ApiStatusError) and is_offer_gone(error):
        raise OfferGoneError(offer_id) from error
    raise error
