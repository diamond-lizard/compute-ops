#!/usr/bin/env python3
# Build shared outcomes without accepting real credentials or dispatching network I/O.
"""Model the effect and receipt of a creation as independent facts."""

import json
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from fake_transport import ScriptedTransport, lost_connection, ok, rate_limited, refused

from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import (
    FailureCause,
    ProviderFailure,
    RejectionCertainty,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from compute_ops.providers.base.provider_quotes import CreateRequest


class Reply(StrEnum):
    """Independent provider scenarios, not HTTP status codes."""

    CREATED = "created"
    OFFER_MISSING = "offer-missing"
    RATE_UNKNOWN = "rate-unknown"
    LOST = "lost-reply"


@dataclass(slots=True)
class FakeCreation:
    """Allocate in memory before returning a successful or lost response."""

    reply: Reply
    requests: list[CreateRequest]
    inventory: dict[str, ResourceId]

    def create_instance(self, request: CreateRequest) -> ResourceId:
        """Dispatch once; an unreadable receipt is not a negative inventory."""
        self.requests.append(request)
        if self.reply is Reply.OFFER_MISSING:
            failure = ProviderFailure(
                FailureCause.OTHER, RejectionCertainty.PROVEN_REJECTED
            )
            raise ProviderCallError(failure, "the named offer is no longer listed")
        if self.reply is Reply.RATE_UNKNOWN:
            raise ProviderCallError(
                ProviderFailure(FailureCause.RATE_LIMIT), "outcome uncertain"
            )
        ref = ResourceId("testcloud", f"pod_east:{len(self.requests)}")
        self.inventory[request.attempt_label] = ref
        if self.reply is Reply.LOST:
            raise ProviderCallError(
                ProviderFailure(FailureCause.NETWORK), "look up the attempt label"
            )
        return ref


def vast_creation(reply: Reply, label: str) -> ScriptedTransport:
    """Only a later inventory read can recover the ID after a lost reply."""
    if reply is Reply.OFFER_MISSING:
        return ScriptedTransport([refused(404, "no_such_ask", "offer disappeared")])
    if reply is Reply.RATE_UNKNOWN:
        return ScriptedTransport([rate_limited()])
    if reply is Reply.LOST:
        row = {"id": 71, "label": label, "actual_status": "running"}
        page = {"instances": [row], "total_instances": 1, "next_token": None}
        return ScriptedTransport([lost_connection(), ok(json.dumps(page))])
    return ScriptedTransport([ok('{"success":true,"new_contract":71}')])
