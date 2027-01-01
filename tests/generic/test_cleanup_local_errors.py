#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_cleanup_local_errors.py
"""A local error after a create must not leave the instance billing."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from bootstrap_support import located
from local_failure_support import ERRORS, Raising, delivered
from readiness_fakes import World
from rent_delivery_support import Site, plan_of, ports_of
from test_rent_delivery import deleter
from unsaved_create_support import Clock

from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.ssh_target import SshTarget

BOTH = [("instance", "4242"), ("volume", "0011")]


@pytest.mark.parametrize(("error", "said"), ERRORS)
def test_an_error_launching_ssh_destroys_the_rental_once(
    tmp_path: Path, error: Exception, said: str
) -> None:
    ssh, port = Raising(error, at="ssh"), deleter()
    site = Site(parent=tmp_path, port=port, world=World(fake=ssh))
    done = delivered(site, plan_of(site))
    assert (done.status, port.sends) == (Status.FAILED, BOTH)
    assert [line[0] for line in ssh.commands] == ["ssh"]
    assert said in done.detail
    assert "SECRET" not in done.detail


@pytest.mark.parametrize(("error", "said"), ERRORS)
def test_a_failed_state_write_after_the_id_is_saved_destroys_the_rental(
    tmp_path: Path, error: Exception, said: str
) -> None:
    site, clock = Site(parent=tmp_path, port=deleter()), Clock()
    site.access = replace(site.access, clock=clock)

    def full(found: Resource, seen: Callable[[], None], waiting: object) -> SshTarget:
        clock.failures.append(error)  # the next write records the sighting
        return located(found, seen, waiting)

    done = delivered(site, plan_of(site), replace(ports_of(site), target=full))
    assert site.port is not None
    assert (done.status, site.port.sends) == (Status.FAILED, BOTH)
    assert site.world.fake.commands == []
    assert said in done.detail


@pytest.mark.parametrize(("error", "said"), [ERRORS[0], ERRORS[2], ERRORS[3]])
def test_one_failed_keygen_after_the_key_arrived_still_cleans_up(
    tmp_path: Path, error: Exception, said: str
) -> None:
    ssh, port = Raising(error, at="ssh-keygen", times=1), deleter()
    site = Site(parent=tmp_path, port=port, world=World(fake=ssh))
    done = delivered(site, plan_of(site))
    assert (done.status, port.sends) == (Status.FAILED, BOTH)
    assert [line[0] for line in ssh.commands][:2] == ["ssh", "ssh-keygen"]
    assert ("Cannot read the pin file" if said == "disk full" else said) in done.detail


def test_a_lasting_keygen_failure_says_the_instance_was_not_destroyed(
    tmp_path: Path,
) -> None:
    ssh, port = Raising(OSError("gone"), at="ssh-keygen"), deleter()
    site = Site(parent=tmp_path, port=port, world=World(fake=ssh))
    done = delivered(site, plan_of(site))
    assert (done.status, port.sends) == (Status.FAILED, [])
    assert "instance vast:4242 was not destroyed" in done.detail
    assert "`compute-ops destroy-instance vast:4242`" in done.detail
    after = "once Vast no longer lists it, discard its record with"
    assert f"{after} `compute-ops forget --instance vast:4242`" in done.detail
