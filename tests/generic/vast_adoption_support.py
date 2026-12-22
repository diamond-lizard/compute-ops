#!/usr/bin/env python3
# Build a real disposable site and script only the Vast transport and the proofs.
"""Answers are spelled as the provider spells them; state and writer are real."""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from adoption_fixtures import named
from adoption_recovery_support import facts
from adoption_support import LABEL
from destroy_support import site
from fake_client import scripted_client
from fake_transport import ok
from host_key_fakes import Transport, Verifier
from state_fixtures import viewed

from compute_ops.core.adopt import adopt
from compute_ops.providers.vast.adoption import VastAdoptionAccess, vast_adoption

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from adoption_fixtures import Operator
    from destroy_support import Site

    from compute_ops.core.adoption_types import AdoptionResult
    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.verified_account import VerifiedAccount


def row(native: int = 9, label: str | None = LABEL) -> dict[str, object]:
    """Spell one instance as the inventory shows it; a hidden label is omitted."""
    body: dict[str, object] = {"id": native, "actual_status": "running"}
    return body if label is None else {**body, "label": label}


def single(native: int = 9, label: str | None = LABEL) -> str:
    """Spell the answer to one exact instance read."""
    return json.dumps({"instances": row(native, label)})


def listing(rows: list[dict[str, object]], total: int, token: str | None = None) -> str:
    """Spell one page of the unfiltered instance inventory."""
    return json.dumps(
        {"instances": rows, "total_instances": total, "next_token": token}
    )


def volumes(rows: list[dict[str, object]]) -> str:
    """Spell the volume inventory, which Vast cannot filter or page."""
    return json.dumps({"volumes": rows})


def later_page() -> list[str]:
    """One whole read pass: the exact ID, then a label on the second page."""
    other = listing([row(1, "other")], 2, "t")
    return [single(), other, listing([row()], 2)]


@dataclass(frozen=True, slots=True)
class Scene:
    """A real site, the scripted transport and proofs, and the access built on them."""

    place: Site
    transport: Transport
    verifier: Verifier
    access: VastAdoptionAccess


def scene(
    parent: Path,
    answers: Sequence[str],
    proofs: Sequence[VerifiedAccount | None] | None = None,
) -> Scene:
    """Bind a real site and script what the provider and the account will say."""
    place = site(parent)
    root = place.bound.root
    transport = Transport(root, [ok(text) for text in answers])
    verifier = Verifier(root, list(proofs or (place.bound.account,)))
    client = scripted_client(transport)
    access = VastAdoptionAccess(client, verifier, root, place.access.clock)
    return Scene(place, transport, verifier, access)


def adopt_it(
    this: Scene, kind: ResourceKind, native: str, operator: Operator
) -> AdoptionResult:
    """Adopt through the Vast composition and the real neutral flow."""
    ask = operator.confirmation()
    return adopt(vast_adoption(this.access, ask), named(kind, native))


def state_of(this: Scene) -> tuple[object, ...]:
    """Everything a refusal must leave alone, including recovery receipts."""
    with viewed(this.place.bound.root) as db:
        receipts = db.execute("SELECT count(*) FROM restoration_action").fetchone()
    return (*facts(this.place), receipts)
