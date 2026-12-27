#!/usr/bin/env python3
# Imported by the tests which rent through the public opener's composition.
"""The real account verifier over a scripted wire, and state bound to its account.

``open_vast_session`` builds its own HTTPS transport and takes none, so the same
objects are put together here over a transport the test supplies.
"""

from typing import TYPE_CHECKING

from fake_client import scripted_client
from state_fixtures import ScriptedOwner, bind
from vast_rental_wire_support import USER

from compute_ops.api import VastSession
from compute_ops.providers.base.verified_account import VerifiedAccount
from compute_ops.providers.vast.account_access import personal_account_verifier

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.api import LocalState
    from compute_ops.providers.vast.http_transport import HttpTransport

ANSWERED = VerifiedAccount(
    "vast", str(USER), 1_700_000_000_000_000, sees_every_instance=True
)


def composed_session(wire: HttpTransport, local: LocalState) -> VastSession:
    """Compose a session as the public opener does, over ``wire``."""
    verify = personal_account_verifier(local.clock)
    return VastSession(scripted_client(wire), verify, local)


def bound_root(parent: Path) -> Path:
    """Publish state below ``parent`` bound to the account the rental wire holds."""
    parent.mkdir(parents=True, exist_ok=True)
    return bind(parent, ScriptedOwner((ANSWERED,))).root
