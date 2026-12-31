#!/usr/bin/env python3
# Check a rent's second look and its three separate questions on real state.
"""Nothing is sent: the delivery ports fail the test the moment they are used."""

from dataclasses import dataclass, field, replace
from functools import partial
from typing import TYPE_CHECKING, Never

import pytest
from fake_terminal import FakeTerminal
from fake_waiting import FakeClock, instant_waiting
from name_support import FREE_NAMES
from readiness_fakes import World, ports_for
from rent_preview_support import REQUEST, Scene, held, survivor
from state_fixtures import committed

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.rent import rent
from compute_ops.core.rent_delivery_types import DeliveryPorts
from compute_ops.core.rent_types import Askers, RentPorts, RentResult, Status
from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from collections.abc import Callable

    from destroy_support import Site


def bump(scene: Scene) -> None:
    with writer(scene.access.root) as owner, committed(owner, scene.account) as db:
        db.execute("UPDATE installation SET revision = revision")


def vanish(scene: Scene) -> None:
    scene.port.seen[:] = [Presence.ABSENT]


@dataclass
class Talk:
    """Scripted answers and hooks per question; records the writer state at each."""

    scene: Scene
    replies: dict[str, str] = field(default_factory=dict)
    hooks: dict[str, Callable[[], None]] = field(default_factory=dict)
    asked: list[tuple[str, bool]] = field(default_factory=list)
    sends: list[object] = field(default_factory=list)


def answer(talk: Talk, who: str, _: str) -> str:
    talk.asked.append((who, held(talk.scene.access.root)))
    talk.hooks.get(who, lambda: None)()
    return talk.replies.get(who, "yes")


def run(talk: Talk, *, advance: bool = False) -> RentResult:
    scene, ask = talk.scene, partial(answer, talk)

    def never(*_: object) -> Never:
        talk.sends.append("a provider call was attempted")
        raise AssertionError

    wait, ready = instant_waiting(FakeClock()), ports_for(World(), never)
    args = (never, never, scene.lookup, wait, lambda *_: ready, ready.boot.reader)
    delivery = DeliveryPorts(*args, never, never, FREE_NAMES)
    ports = RentPorts(scene.preflight(), delivery, never)
    said = Confirmation(advance, partial(ask, "consent"), None, FakeTerminal())
    charge = Terminal(partial(ask, "charges"), None, FakeTerminal())
    retry = Terminal(partial(ask, "retry"), None, FakeTerminal())
    return rent(scene.access, REQUEST, ports, Askers(said, charge, retry))


@pytest.mark.parametrize("change", [bump, vanish])
def test_a_change_after_consent_refuses_for_a_fresh_preview(
    installed_site: Site, change: Callable[[Scene], None]
) -> None:
    scene = survivor(installed_site)
    talk = Talk(scene, hooks={"consent": lambda: change(scene)})
    assert run(talk).status is Status.STALE
    assert (talk.sends, talk.asked) == ([], [("charges", False), ("consent", False)])


def test_charges_come_first_and_advance_consent_never_answers_them(
    installed_site: Site,
) -> None:
    talk = Talk(survivor(installed_site), replies={"charges": "no"})
    assert run(talk, advance=True).status is Status.CHARGES
    assert (talk.sends, talk.asked) == ([], [("charges", False)])


@pytest.mark.parametrize(("value", "error"), [(-1, ValueError), (True, TypeError)])
def test_the_retry_bound_must_be_a_nonnegative_integer(
    value: object, error: type[Exception]
) -> None:
    with pytest.raises(error):
        replace(REQUEST, retries=value)  # type: ignore[arg-type]
