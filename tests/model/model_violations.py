#!/usr/bin/env python3
# Break each invariant on purpose, at the provider boundary or in the model.
"""Nothing in the product is changed; each function only acts and records."""

from typing import TYPE_CHECKING

from model_walk_support import cleaned

from compute_ops.core.deletion_port import Target
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from model_machine import Lifecycle

VOLUME = Target(ResourceId("vast", "101"), ResourceKind.VOLUME)
KEY = ("volume", "101")


def repeat_while_uncertain(machine: Lifecycle) -> None:
    machine.site.ledger.uncertain.add("first")
    machine.site.ledger.create("second")


def send_twice(machine: Lifecycle) -> None:
    machine.site.ledger.create("once")
    machine.site.ledger.create("once")


def delete_pre_existing(machine: Lifecycle) -> None:
    machine.outside(kind="volume")
    machine.site.world.origin = "cleanup"
    machine.site.world.send(VOLUME)


def too_many_tries(machine: Lifecycle) -> None:
    machine.outside(kind="volume")
    machine.site.ledger.grant(KEY)
    machine.site.world.fault = "stuck"
    for _ in range(4):
        machine.site.world.send(VOLUME)


def tries_given_back(machine: Lifecycle) -> None:
    machine.outside(kind="volume")
    machine.adopt(pick=0)
    machine.destroy(pick=0, fault="before", advance=False)
    machine.safe()
    # As if two requests had been seen where the state now records one.
    machine.site.ledger.explicit[KEY] = 2


def restored_with_a_pending_delete(machine: Lifecycle) -> None:
    machine.outside(kind="volume")
    machine.adopt(pick=0)
    machine.destroy(pick=0, fault="before", advance=False)
    machine.backup()
    machine.restore(pick=0)
    machine.safe()


def use_retired_consent(machine: Lifecycle) -> None:
    restored_with_a_pending_delete(machine)
    machine.site.world.origin = "resume"
    machine.site.world.send(VOLUME)


def act_in_advance(machine: Lifecycle) -> None:
    restored_with_a_pending_delete(machine)
    machine.site.world.origin = "advance"
    machine.site.world.send(VOLUME)


def restore_drops(machine: Lifecycle) -> None:
    machine.site.ledger.uncertain.add("first")
    machine.site.ledger.restored(frozenset(), frozenset())


def recovery_unnoticed(machine: Lifecycle) -> None:
    machine.site.ledger.recovering = True


def clean_retired_rental(machine: Lifecycle) -> None:
    cleaned(machine, "plain", "ok", fault="before")
    machine.backup()
    machine.restore(pick=0)
    machine.site.world.origin = "cleanup"
    machine.site.world.send(Target(ResourceId("vast", "101"), ResourceKind.INSTANCE))
