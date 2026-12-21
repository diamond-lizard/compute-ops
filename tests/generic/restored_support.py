#!/usr/bin/env python3
# Share cases and checks for restored-pin status and retrieval tests.
"""Scripted provider answers and account verifiers, and the saved-command checks."""

import shlex
from typing import TYPE_CHECKING

from checked_provider import ScriptedVerifier, instance_at
from checked_support import ACCOUNT
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok, refused
from pin_support import slot_file
from retrieval_support import INSTANCE_ANSWER
from state_fixtures import viewed

from compute_ops.core.openssh_options import NO_REINTERPRETATION
from compute_ops.core.reconcile_types import ResourceView
from compute_ops.core.state.pins import host_key
from compute_ops.core.state.snapshots import observe
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from retrieval_support import Pinned

    from compute_ops.providers.vast.http_types import HttpResponse
    from compute_ops.providers.vast.vast_client import VastClient

VIEW = ResourceView(ResourceKind.INSTANCE, "label", ResourceId("vast", "9"), 1)
ABSENT = ok('{"instances": null}')
FAILED = refused(403, "forbidden", "not allowed")
OTHER = VerifiedAccount("vast", "8", 1)
FOREIGN = VerifiedAccount("another", "7", 1)
GOOD = ok(INSTANCE_ANSWER)
# expected check, provider answer, proof the verifier gives, verifier supplied
CASES = [
    ("confirmed", GOOD, ACCOUNT, True),
    ("changed", ok(instance_at("elsewhere", 200)), ACCOUNT, True),
    ("changed", ok(instance_at("proxy", 101)), ACCOUNT, True),
    ("unverified", ok(instance_at("proxy", 100, number=10)), ACCOUNT, True),
    ("unverified", ok(instance_at("Proxy", 100)), ACCOUNT, True),
    ("unverified", ok(instance_at("elsewhere", 0)), ACCOUNT, True),
    ("unverified", ABSENT, ACCOUNT, True),
    ("unverified", FAILED, ACCOUNT, True),
    ("unverified", ok('{"unexpected": 1}'), ACCOUNT, True),
    ("unverified", GOOD, None, True),
    ("unverified", GOOD, ACCOUNT, False),
    ("unverified", GOOD, OTHER, True),
    ("unverified", GOOD, FOREIGN, True),
]


def provider(
    *answers: HttpResponse,
    proof: VerifiedAccount | None = ACCOUNT,
    supplied: bool = True,
) -> tuple[VastClient, ScriptedTransport, ScriptedVerifier | None]:
    """Return a client answering each read in turn, and the run's verifier."""
    transport = ScriptedTransport(list(answers))
    verifier = ScriptedVerifier(proof) if supplied else None
    return scripted_client(transport), transport, verifier


def state_of(held: Pinned) -> object:
    """Capture everything status must leave exactly as it found it."""
    root = held.bound.root
    with viewed(root) as db:
        recorded = (host_key(db, 1), stamp(db))
    return recorded, slot_file(root).read_text(), observe(root).inventory.names


def assert_strict(command: object, held: Pinned, program: str) -> list[str]:
    """Assert a command trusts the saved file and key and only the saved address."""
    assert isinstance(command, str)
    parts = shlex.split(command)
    assert parts[:3] == [program, "-F", "/dev/null"]
    assert f"UserKnownHostsFile={slot_file(held.bound.root)}" in parts
    assert "StrictHostKeyChecking=yes" in parts
    assert "GlobalKnownHostsFile=none" in parts
    assert set(NO_REINTERPRETATION) <= set(parts)
    assert "Port=100" in parts
    assert not {"-p", "-P"} & set(parts)
    assert parts[parts.index("-i") + 1] == "/keys/to the machine"
    return parts
