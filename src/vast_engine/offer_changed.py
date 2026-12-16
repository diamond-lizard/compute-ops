#!/usr/bin/env python3
# Describe a live offer that no longer matches the terms accepted for it.
"""A refusal that names the volume already made and kept, when there is one."""

from typing import Final

NOTHING_SENT: Final = (
    "Nothing further has been sent: search again and accept the new terms"
)


class OfferChangedError(Exception):
    """Raised when the live offer no longer carries the terms that were accepted."""

    def __init__(
        self, offer_id: int, what: str, accepted: str, live: str, kept: str | None
    ) -> None:
        """Record which term differs and any volume already created and kept."""
        self.offer_id = offer_id
        self.kept = kept
        after = NOTHING_SENT
        if kept is not None:
            after = (
                f"Volume {kept} was already created and is kept, still costing "
                f"storage; no instance was created. Search again, then reuse or "
                f"destroy that volume"
            )
        message = (
            f"offer {offer_id} no longer matches the accepted terms: {what} was "
            f"accepted as {accepted} but is now {live}. {after}"
        )
        super().__init__(message)
