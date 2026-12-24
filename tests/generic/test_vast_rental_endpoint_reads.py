#!/usr/bin/env python3
# Check which endpoint reads report that the instance has been shown.
"""Only a record of exactly this instance, for the proven account, counts."""

import contextlib
from functools import partial
from pathlib import Path

import pytest
from fake_client import scripted_client
from vast_rental_wire_support import HOST, NEW, PORT, Wire

from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.verified_account import VerifiedAccount
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.rental_adapter_startup import pending_target

INSTANCE = ResourceId("vast", str(NEW))
FULL: dict[str, object] = {"id": NEW, "ssh_host": HOST, "ssh_port": PORT}
PROOF = VerifiedAccount("vast", "a:b", 1)


@pytest.mark.parametrize(
    ("record", "proof", "reads"),
    [
        ({"id": NEW}, PROOF, 1),
        ({**FULL, "ssh_host": "Bad Host"}, PROOF, 1),
        ({**FULL, "id": NEW + 1}, PROOF, 0),
        (None, PROOF, 0),
        (FULL, VerifiedAccount("other", "a:b", 1), 0),
    ],
)
def test_only_a_read_of_this_instance_is_reported(
    record: dict[str, object] | None, proof: VerifiedAccount, reads: int
) -> None:
    wire, seen = Wire(), list[None]()
    wire.record = record
    with contextlib.suppress(UnverifiedPinError, InstanceAbsentError):
        pending_target(
            scripted_client(wire),
            Path("/keys/vast"),
            INSTANCE,
            proof,
            partial(seen.append, None),
        )
    assert len(seen) == reads
