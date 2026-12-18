#!/usr/bin/env python3
# Share cases and checks for restored-pin status and retrieval tests.
"""Scripted provider answers and account verifiers, and the saved-command checks."""

import shlex
from typing import TYPE_CHECKING

from checked_provider import ScriptedVerifier, instance_at
from checked_support import ACCOUNT, kept_pin
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok, refused
from pin_support import slot_file
from retrieval_support import INSTANCE_ANSWER
from state_fixtures import viewed

from vast_engine.checked_command import NO_REINTERPRETATION
from vast_engine.reconcile_types import ResourceView
from vast_engine.state.bindings import VerifiedAccount
from vast_engine.state.pins import host_key
from vast_engine.state.snapshots import observe
from vast_engine.state.transactions import stamp

if TYPE_CHECKING:
    from pathlib import Path

    from retrieval_support import Pinned

    from vast_engine.http_types import HttpResponse
    from vast_engine.vast_client import VastClient

VIEW = ResourceView("instance", "label", vast_id=9, machine_id=1)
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


def restored(parent: Path) -> Pinned:
    """Return a pin carried through a restore, with its file in place."""
    return kept_pin(parent, carried=True)


def assert_strict(
    command: object, held: Pinned, program: str, port_flag: str
) -> list[str]:
    """Assert a command trusts the saved file and key and only the saved address."""
    assert isinstance(command, str)
    parts = shlex.split(command)
    assert parts[:3] == [program, "-F", "/dev/null"]
    assert f"UserKnownHostsFile={slot_file(held.bound.root)}" in parts
    assert "StrictHostKeyChecking=yes" in parts
    assert "GlobalKnownHostsFile=none" in parts
    assert set(NO_REINTERPRETATION) <= set(parts)
    assert parts[parts.index(port_flag) + 1] == "100"
    assert parts[parts.index("-i") + 1] == "/keys/to the machine"
    return parts
