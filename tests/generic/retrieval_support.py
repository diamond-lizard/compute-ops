#!/usr/bin/env python3
# Build an installation whose one instance has no pin, a pending one or a usable one.
"""Reach commands are judged against real pin state, never against a stand-in."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from pin_fixtures import bootstrap_pending, usable
from pin_support import fingerprints
from rental_fixtures import running
from state_fixtures import Bound, bind

from compute_ops.core.config_schema import GenericConfig, RetryConfig
from compute_ops.core.usable_known_hosts import PinLookup

if TYPE_CHECKING:
    from rental_fixtures import Execution

    from compute_ops.core.state.bindings import VerifyOwner
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.identity import ResourceId

INSTANCE_ANSWER = '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100}}'
RECORD = {"ssh_host": "proxy", "ssh_port": 100}
ENDPOINT = "proxy:100"


@dataclass(frozen=True, slots=True)
class Pinned:
    """A bound installation, its one confirmed instance and a pin lookup."""

    bound: Bound
    instance: Resource
    lookup: PinLookup

    @property
    def identity(self) -> ResourceId:
        """Return the instance's qualified identity."""
        return self.instance.target.identity


def config() -> GenericConfig:
    """Return the operator's settings, pointing at a key that need not exist."""
    return GenericConfig(
        vast_api_key_pass_entry="vast/api-key",
        ssh_private_key_path=Path("/keys/to the machine"),
        instance_disk_gb=64,
        volume_size_gb=128,
        volume_mount_path="/volume",
        readiness_timeout_seconds=300,
        status_check_interval_seconds=10,
        retry=RetryConfig(1, 4, 3),
    )


def pinned(
    parent: Path, stage: str = "usable", verify: VerifyOwner | None = None
) -> Pinned:
    """Confirm instance 9, then pin it as far as ``stage`` says."""
    return pinned_in(bind(parent, verify), stage)


def pinned_in(bound: Bound, stage: str = "usable") -> Pinned:
    """Confirm and pin an instance on an independently supplied installation."""
    with running(bound) as run:
        instance = run.confirm("9")
        advance(run, instance, stage)
    return Pinned(bound, instance, PinLookup(bound.root, bound.account, fingerprints))


def advance(run: Execution, instance: Resource, stage: str) -> None:
    """Take the instance's pin to ``none``, ``pending`` or ``usable``."""
    if stage == "none":
        return
    pending = bootstrap_pending(run, instance, ENDPOINT)
    if stage == "usable":
        usable(run, pending, "SHA256:first")
