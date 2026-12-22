#!/usr/bin/env python3
# Check an answer stands only for what was shown, and local conflicts stay refused.
"""Evidence, recovery and installation changes at the prompt; ordinary work refused."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator, named, run, unresolved
from adoption_recovery_support import facts
from adoption_support import LABEL, FakePort
from destroy_recovery_support import restore
from destroy_support import site
from recovery_site_checks import complete
from state_fixtures import ScriptedOwner

from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site

VOLUME, KEY = ResourceKind.VOLUME, (ResourceKind.VOLUME, "11")
OTHER = "compute_ops_" + "b" * 32
ASK = named(VOLUME, "11")
CHANGES: dict[str, tuple[Callable[[Site, FakePort], object], str]] = {
    "relabelled": (lambda _, port: port.live.update({KEY: OTHER}), "changed"),
    "vanished": (lambda _, port: port.live.clear(), "not on the account"),
    "duplicated": (lambda _, p: p.live.update({(VOLUME, "12"): LABEL}), "duplicates"),
    "adopted first": (
        lambda p, port: run(p, port, ASK, Operator().confirmation()),
        "already recorded",
    ),
    "restored": (lambda place, _: restore(place), "changed"),
}


@pytest.mark.parametrize("name", CHANGES)
def test_a_change_while_the_prompt_waits_records_nothing_new(
    tmp_path: Path, name: str
) -> None:
    change, match = CHANGES[name]
    place, port = site(tmp_path), FakePort({KEY: LABEL})
    operator = Operator(during=lambda: change(place, port))
    with pytest.raises(StateError, match=match):
        run(place, port, ASK, operator.confirmation())
    assert len(facts(place)[0]) == (1 if name == "adopted first" else 0)


def test_a_recovery_completed_at_the_prompt_voids_the_answer(tmp_path: Path) -> None:
    place, port = site(tmp_path), FakePort({KEY: LABEL})
    restore(place)
    operator = Operator(during=lambda: complete(place))
    with pytest.raises(StateError, match="changed"):
        run(place, port, ASK, operator.confirmation())
    assert facts(place)[0] == []


def test_an_unrelated_revision_at_the_prompt_does_not_void_the_answer(
    tmp_path: Path,
) -> None:
    place, port = site(tmp_path), FakePort({KEY: LABEL, (VOLUME, "30"): OTHER})
    side = named(VOLUME, "30")
    operator = Operator(
        during=lambda: run(place, port, side, Operator().confirmation())
    )
    assert run(place, port, ASK, operator.confirmation()).recovery_pending is False
    assert len(facts(place)[0]) == 2


def test_an_account_that_differs_after_the_answer_records_nothing(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    other = replace(place.bound.account, account_id="someone-else")
    owners = ScriptedOwner((place.bound.account, other))
    elsewhere = replace(place, access=replace(place.access, verify=owners))
    with pytest.raises(StateError, match="account changed"):
        run(elsewhere, FakePort({KEY: LABEL}), ASK, Operator().confirmation())
    assert facts(place)[0] == []


def test_an_ordinary_unresolved_attempt_is_never_adopted_around(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    attempt = unresolved(place, VOLUME)
    before = facts(place)
    port = FakePort({KEY: attempt.label})
    with pytest.raises(StateError, match="ordinary"):
        run(place, port, ASK, Operator().confirmation())
    assert facts(place) == before
