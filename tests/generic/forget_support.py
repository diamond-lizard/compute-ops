#!/usr/bin/env python3
# Run one forget against a scripted provider and a disposable root.
"""Confirmation is given in advance unless a test says otherwise."""

import io
from typing import TYPE_CHECKING

from fake_client import scripted_client
from fake_transport import ScriptedTransport

from vast_engine.confirmation import Confirmation
from vast_engine.forget_flow import forget_record

if TYPE_CHECKING:
    from destroy_support import Site
    from fake_transport import Answer

    from vast_engine.identity import ResourceKind


def agreed() -> Confirmation:
    """Return a confirmation already given in advance."""
    return Confirmation(given_in_advance=True, output=io.StringIO())


def silent() -> Confirmation:
    """Return a confirmation with nobody to ask, showing its summary nowhere."""
    return Confirmation(output=io.StringIO())


def forget(
    place: Site,
    kind: ResourceKind,
    vast_id: int,
    *answers: Answer,
    confirmation: Confirmation | None = None,
) -> list[str]:
    """Forget one kind and number against a scripted provider."""
    return forget_record(
        scripted_client(ScriptedTransport(list(answers))),
        place.access,
        kind,
        vast_id,
        agreed() if confirmation is None else confirmation,
    )
