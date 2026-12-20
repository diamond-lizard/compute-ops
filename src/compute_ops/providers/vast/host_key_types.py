#!/usr/bin/env python3
# Name what an internal host-key replacement is given and what it reports.
"""Everything is supplied by the caller; nothing here discovers a key or a client."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.pin_files import Reader
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.vast_client import VastClient

type ObserveHostKey = Callable[[str, int], bytes]
type Clock = Callable[[], int]


@dataclass(frozen=True, slots=True)
class HostKeyAccess:
    """The client and its own account verifier, local state and the injected tools.

    ``observe`` returns the key record the endpoint presented, never taken from
    the caller's expectation; ``reader`` is a trusted local fingerprint reader.
    ``workspace`` is a trusted directory for short-lived private copies.
    """

    client: VastClient
    verify: AccountVerifier
    root: Path
    clock: Clock
    reader: Reader
    observe: ObserveHostKey
    workspace: Path


@dataclass(frozen=True, slots=True)
class HostKeyRequest:
    """The recorded key the operator expects and the independently verified new one."""

    instance: ResourceId
    old: str
    new: str


@dataclass(frozen=True, slots=True)
class HostKeyOutcome:
    """What was replaced, and whether the old key came from a restored installation."""

    endpoint: str
    old: str
    new: str
    restored: bool
