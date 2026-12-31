#!/usr/bin/env python3
# Imported by the delivery: warn about the size listed for the volume just created.
"""It runs while the volume attempt is current, before the instance is recorded."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.terms import VolumeTerms

if TYPE_CHECKING:
    from compute_ops.core.rent_flow import Flow


def note_listed_size(flow: Flow) -> None:
    """Warn if the new volume's listed size is unknown or not the one bought."""
    run, choice = flow.run, flow.current.volume
    info, terms = None if choice is None else choice.info, run.attempt.quote.terms
    if info is None or not isinstance(terms, VolumeTerms):
        message = "The new volume was not read before its instance"
        raise StateError(message)
    size, bought, name = info.size_gb, terms.requested_gb, qualified(info.ref)
    if size is None:
        provider = info.ref.provider.capitalize()
        flow.ports.warn(
            f"Warning: {provider} lists no usable size for the new volume {name}; "
            f"{bought} GiB was bought; the rental continues"
        )
    elif size != bought:
        flow.ports.warn(
            f"Warning: volume {name} is listed with {size} "
            f"GiB, not the {bought} GiB bought; the rental continues"
        )
