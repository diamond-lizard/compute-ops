#!/usr/bin/env python3
# Check manual adoption refuses everything it cannot verify, with nothing recorded.
"""Consent and provider evidence each stop it before anything is changed."""

import io
from typing import TYPE_CHECKING, NamedTuple

import pytest
from adoption_fixtures import Operator, named, run
from adoption_recovery_support import facts
from adoption_support import LABEL, FakePort
from destroy_records import instance
from destroy_support import site

from compute_ops.core.adoption_types import AdoptionDeclinedError
from compute_ops.core.confirmation import Confirmation
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import Inconclusive

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

type Listing = Callable[[ResourceKind, str], dict[tuple[ResourceKind, str], str]]
INSTANCE, VOLUME = ResourceKind.INSTANCE, ResourceKind.VOLUME
KINDS = [(INSTANCE, "9"), (VOLUME, "11")]
OTHER = {INSTANCE: VOLUME, VOLUME: INSTANCE}


class Case(NamedTuple):
    """What the account lists, who is named, a broken read and the refusal."""

    listing: Listing
    who: str
    broken: Inconclusive | None
    match: str


CASES = [
    Case(lambda k, n: {(k, n): "other_" + "a" * 32}, "vast", None, "complete tool"),
    Case(lambda k, n: {(k, n): "compute_ops_ab"}, "vast", None, "complete tool"),
    Case(lambda k, n: {(OTHER[k], n): LABEL}, "vast", None, "not on the account"),
    Case(lambda k, n: {(k, n + "0"): LABEL}, "vast", None, "not on the account"),
    Case(lambda k, n: {(k, n): LABEL, (k, n + "0"): LABEL}, "vast", None, "duplicates"),
    Case(lambda k, n: {(k, n): LABEL}, "another", None, "provider"),
    Case(lambda k, n: {(k, n): LABEL}, "vast", Inconclusive.FAILED_READ, "Cannot"),
]


@pytest.mark.parametrize(("kind", "native"), KINDS)
@pytest.mark.parametrize("case", CASES)
def test_unverifiable_evidence_is_refused_before_any_question(
    tmp_path: Path, kind: ResourceKind, native: str, case: Case
) -> None:
    place, operator = site(tmp_path), Operator()
    before = facts(place)
    port = FakePort(case.listing(kind, native), broken=case.broken)
    with pytest.raises(StateError, match=case.match):
        run(place, port, named(kind, native, case.who), operator.confirmation())
    assert (operator.asked, facts(place)) == (0, before)


@pytest.mark.parametrize("how", ["advance", "silent"])
def test_advance_or_unreachable_consent_is_refused_before_the_provider_is_read(
    tmp_path: Path, how: str
) -> None:
    place, port = site(tmp_path), FakePort({(INSTANCE, "9"): LABEL})
    before, out = facts(place), io.StringIO()
    advance = how == "advance"
    ask = Confirmation(given_in_advance=advance, output=out, input_stream=io.StringIO())
    with pytest.raises(StateError, match="interactive answer"):
        run(place, port, named(INSTANCE, "9"), ask)
    assert (port.calls, facts(place), out.getvalue()) == ([], before, "")


@pytest.mark.parametrize("reply", ["no", None])
def test_a_decline_or_the_end_of_input_records_nothing(
    tmp_path: Path, reply: str | None
) -> None:
    place, operator = site(tmp_path), Operator(reply)
    before = facts(place)
    port = FakePort({(VOLUME, "11"): LABEL})
    with pytest.raises(AdoptionDeclinedError):
        run(place, port, named(VOLUME, "11"), operator.confirmation())
    assert (operator.asked, facts(place)) == (1, before)


def test_an_ordinary_incomplete_rental_is_not_retained_outside_recovery(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    label = instance(place).target.label
    before = facts(place)
    port = FakePort({(INSTANCE, "9"): label})
    with pytest.raises(StateError, match="already recorded"):
        run(place, port, named(INSTANCE, "9"), Operator().confirmation())
    assert facts(place) == before
