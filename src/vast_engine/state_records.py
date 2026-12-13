"""The typed records speakjump-ops keeps of what it has created.

Every field is JSON-native, so that a record round-trips through the state files
without any bespoke conversion. Fields whose type varies at runtime --- an
identifier vast.ai has not issued yet, a marker not captured yet --- say so
explicitly rather than leaving it to be inferred from a default.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum


class AttemptStatus(StrEnum):
    """How sure speakjump-ops is about one attempt to create a resource.

    ``UNCLEAR`` is its own status rather than a kind of failure: an attempt
    whose outcome could not be determined might well have succeeded, and
    treating it as a failure is what would cause a duplicate to be created.
    """

    UNCONFIRMED = "unconfirmed"
    CONFIRMED = "confirmed"
    UNCLEAR = "unclear"
    ABANDONED = "abandoned"


@dataclass(frozen=True)
class AttemptRecord:
    """An attempt to create one vast.ai resource, recorded before the call.

    Written before anything is created, so that an attempt whose outcome is
    never learned can still be looked up on vast.ai afterwards by its label.
    """

    attempt_id: str
    resource_kind: str
    label: str
    status: str
    created_at: str


@dataclass(frozen=True)
class InstanceRecord:
    """One rented instance, and what was agreed to in renting it.

    ``mount_path`` is the absolute path the instance's volume is mounted at,
    or ``None`` when it was rented with no volume; records written before this
    field existed also read as ``None``.
    """

    attempt_id: str
    label: str
    offer_id: int
    price_per_hour: float
    vast_id: int | None = None
    mount_path: str | None = None


@dataclass(frozen=True)
class VolumeRecord:
    """One persistent cache volume.

    A volume is tied to the physical machine it was created on and cannot move,
    so the machine is recorded: it is what decides where the cache can be used
    again.
    """

    attempt_id: str
    label: str
    offer_id: int
    price_per_hour: float
    machine_id: int
    vast_id: int | None = None


@dataclass(frozen=True)
class HostKeyRecord:
    """The host key fingerprint one instance presented when first connected to.

    Kept against the vast.ai instance identifier rather than the address it was
    reached at: vast.ai hands out proxy hosts and port numbers that are recycled
    between instances, so an address-keyed record would report an unrelated
    instance's key as this one having changed.
    """

    instance_vast_id: int
    fingerprint: str
    recorded_at: str


@dataclass(frozen=True)
class RunRecord:
    """One launched run, and what it was asked to produce.

    Kept so that a run whose outcome later comes back undetermined can still be
    investigated without first reconnecting to the instance to remember what it
    was even supposed to do. Unlike the others, this has no counterpart on
    vast.ai, and so is never part of the reconciliation check.
    """

    run_id: str
    instance_vast_id: int
    launched_at: str
    requested: Mapping[str, object] = field(default_factory=dict)
    restart_marker: str | None = None
