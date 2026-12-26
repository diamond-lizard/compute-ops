#!/usr/bin/env python3
# Check whole Vast rentals against the account the state area is bound to.
"""The real verifier runs over scripted ownership reads; only the wire is fake."""

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

import pytest
from fake_access import reopened
from fake_client import scripted_client
from fake_transport import refused
from ownership_wire import UNPROVEN, Owned, verifier
from state_fixtures import ScriptedOwner, bind
from vast_rental_adapter_support import Owner, Rig

from compute_ops.core.rent_types import Status
from compute_ops.core.rental_selection_types import Refusal, SelectionError
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.providers.vast.rental_adapter import VastRentalWiring

DIFFERS = "differs from the bound one"
DENIED = refused(403, "forbidden", "denied")
FAULTS: dict[str, tuple[dict[str, object], str]] = {
    "team-key": ({"team": 5}, UNPROVEN),
    "no-key-id": ({"key_id": None}, UNPROVEN),
    "other-account": ({"account": 8}, DIFFERS),
    "403": ({"failure": DENIED}, "account verification failed"),
}


class OwnedRig(Rig):
    """A rig bound to account 7 whose ownership the real verifier reads."""

    owned: Owned

    def __post_init__(self) -> None:
        """Bind a fresh root to account 7 and answer as its personal key."""
        self.parent.mkdir(parents=True, exist_ok=True)
        seven = VerifiedAccount("vast", "7", 1)
        self.bound = bind(self.parent, verify=ScriptedOwner((seven,)))
        self.access = reopened(self.bound)
        self.owned = Owned(inner=self.wire, account=7)
        self.owner, self.client = Owner(None), scripted_client(self.owned)

    def wiring(self) -> VastRentalWiring:
        """Wire the rig as usual, but prove ownership with the real verifier."""
        return replace(Rig.wiring(self), verify=verifier())


def assert_refused(
    rig: Rig, apply: Callable[[], object], text: str, *, after: bool
) -> None:
    """Refuse with the fault present from the start, or landing after consent."""
    if not after:
        apply()
    asked = list[object]()
    with pytest.raises(SelectionError) as caught:
        rig.rent(change=lambda _: asked.append(apply()))
    assert caught.value.reason is Refusal.ACCOUNT
    assert text in str(caught.value)
    assert len(asked) == int(after)
    assert not rig.wire.sent("PUT")


@pytest.mark.parametrize("key_id", [7, 8], ids=["same-key", "rotated-key"])
def test_a_personal_key_of_the_bound_account_rents(tmp_path: Path, key_id: int) -> None:
    rig, asked = OwnedRig(tmp_path), list[object]()
    turn: Callable[[], object] = partial(setattr, rig.owned, "key_id", key_id)
    result = rig.rent(change=lambda _: asked.append(turn()))
    assert result.status is Status.RENTED
    assert len(asked) == 1
    assert len(rig.wire.sent("PUT")) == 1


@pytest.mark.parametrize("after", [False, True], ids=["before", "between"])
@pytest.mark.parametrize(("fault", "text"), FAULTS.values(), ids=FAULTS)
def test_an_unproven_owner_sends_no_create(
    tmp_path: Path, fault: dict[str, object], text: str, *, after: bool
) -> None:
    rig = OwnedRig(tmp_path)
    assert_refused(rig, partial(vars(rig.owned).update, fault), text, after=after)
    assert rig.owned.requests
    assert after or not rig.owned.others


def test_an_injected_verifier_must_prove_the_bound_account(tmp_path: Path) -> None:
    early, late = Rig(tmp_path / "early"), Rig(tmp_path / "late")
    fault = partial(setattr, early.owner, "account", VerifiedAccount("vast", "8", 1))
    assert_refused(early, fault, DIFFERS, after=False)
    assert not early.wire.requests
    fault = partial(setattr, late.owner, "account", None)
    assert_refused(late, fault, UNPROVEN, after=True)
