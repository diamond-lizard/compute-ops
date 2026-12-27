#!/usr/bin/env python3
# Define the shared, renderer-independent model of conditions needing attention.
"""Plain values; an issue never grants authority to act on its resource."""

from dataclasses import KW_ONLY, dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId, ResourceKind


class IssueType(StrEnum):
    """Stable contract values; renderers and callers may rely on each string."""

    UNEXPECTED_DISAPPEARANCE = "unexpected_disappearance"
    GONE_AFTER_DESTROY = "gone_after_destroy"
    DESTROY_FAILED = "destroy_failed"
    DESTROY_UNCERTAIN = "destroy_uncertain"
    UNRESOLVED_CREATION = "unresolved_creation"
    UNRECORDED_RESOURCE = "unrecorded_resource"
    LATE_RESOURCE = "late_resource"
    INCOMPLETE_READINESS = "incomplete_readiness"
    INTERRUPTED_OPERATION = "interrupted_operation"
    ORPHANED_HOST_KEY = "orphaned_host_key"
    UNSEEN_INSTANCE = "unseen_instance"
    RETURNED_INSTANCE = "returned_instance"
    CONTRADICTORY_RECORDS = "contradictory_records"


@dataclass(frozen=True, slots=True)
class Issue:
    """One condition; an absent field was not established, never a guess.

    ``provider`` stays explicit for conditions that have no resource ID.
    ``action`` is plain advice, naming a command only when one exists and is safe.
    ``misfit`` says the instance's saved records disagree, so only forced
    forgetting, after the console, is advised.
    """

    type: IssueType
    _: KW_ONLY
    provider: str | None = None
    kind: ResourceKind | None = None
    ref: ResourceId | None = None
    attempt_id: str | None = None
    operation_id: str | None = None
    stage: str | None = None
    remaining: int | None = None
    at: int | None = None
    action: str | None = None
    label: str | None = None
    pin_name: str | None = None
    delete_id: str | None = None
    misfit: bool = False
