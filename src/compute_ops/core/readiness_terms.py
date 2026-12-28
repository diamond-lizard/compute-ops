#!/usr/bin/env python3
# Read what a rental's readiness promised, and what it is injected with.
"""Timeouts, volume, mount path and level as accepted before anything was spent."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.last_report import LastReport
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.instance_access import Access
    from compute_ops.core.openssh_options import HostKeyTrust
    from compute_ops.core.ssh_transport import SshTransport
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.readiness import Readiness
    from compute_ops.core.state.rental import MountLevel
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId


@dataclass(frozen=True, slots=True)
class ReadinessTerms:
    """The original acceptance, with the facts durably recorded so far."""

    facts: Readiness
    readiness_timeout_s: int
    mount_timeout_s: int | None


@dataclass(frozen=True, slots=True)
class MountTarget:
    """The exact attachment that was promised, and its stage's own bound."""

    volume: ResourceId
    instance: ResourceId
    mount_path: str
    required: MountLevel
    seconds: int


@dataclass(frozen=True, slots=True)
class BootstrapPorts:
    """How first-use trust reaches an instance and waits for it to answer."""

    transport_for: Callable[[Path, HostKeyTrust], SshTransport]
    startup: Callable[[Access, Waiting], None]
    reader: Reader
    said: Callable[[], LastReport] = LastReport  # of the starting instance


class AttachmentRejectedError(Exception):
    """The volume or its identity is definitively not the promised one."""


class AttachmentNotVerifiedError(Exception):
    """The mount stage ran out of time without positive evidence."""

    def __init__(self, target: MountTarget) -> None:
        """Name the attachment and the stage's own bound."""
        super().__init__(
            f"no verified attachment of {qualified(target.volume)} at "
            f"{target.mount_path} on {qualified(target.instance)} "
            f"within {target.seconds}s"
        )


def read_terms(root: Path, attempt_id: str) -> ReadinessTerms:
    """Read the terms and facts of a confirmed instance attempt, fresh each time."""
    with installation(root) as tree, snapshot(tree) as db:
        facts = readiness(db, attempt_id)
        row = db.execute(
            "SELECT readiness_timeout_s, mount_timeout_s FROM rental WHERE op_id = ?",
            (facts.op_id,),
        ).fetchone()
    if row is None:
        message = "No accepted readiness terms for this rental"
        raise StateError(message)
    return ReadinessTerms(facts, row[0], row[1])


def mount_target(terms: ReadinessTerms, instance: ResourceId) -> MountTarget | None:
    """Return the promised attachment, or None when the rental has no volume."""
    facts = terms.facts
    path, required, seconds = facts.mount_path, facts.required, terms.mount_timeout_s
    if facts.volume is None:
        return None
    if path is None or required is None or seconds is None:
        message = "The accepted attachment terms are incomplete"
        raise StateError(message)
    return MountTarget(facts.volume, instance, path, required, seconds)
