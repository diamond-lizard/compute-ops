#!/usr/bin/env python3
# Imported through compute_ops.lifecycle: join one session to each guarded operation.
"""Compose each lifecycle operation; every safety rule stays in the operation."""

from typing import TYPE_CHECKING

from compute_ops.core.adopt import adopt as adopt_recorded
from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_gone import TargetGoneError
from compute_ops.core.forget_run import forget as forget_vanished
from compute_ops.core.host_key_record_types import HostKeyRecording
from compute_ops.core.record_host_key import record_host_key as record_presented
from compute_ops.core.settle_attempt import Request
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.adoption import VastAdoptionAccess, vast_adoption
from compute_ops.providers.vast.destroy_send import VastDeletionPort
from compute_ops.providers.vast.host_key_recording import VastHostKeyPort
from compute_ops.providers.vast.instance_states import InstanceAbsentError
from compute_ops.providers.vast.rental_adapter import VastRentalWiring, rent_vast
from compute_ops.providers.vast.settle_flow import settle_vast_attempt

if TYPE_CHECKING:
    from compute_ops.api_inputs import HostKeyTools, RentalTools
    from compute_ops.api_types import VastSession
    from compute_ops.core.adoption_types import AdoptionResult, AdoptRequest
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.host_key_record_types import RecordOutcome, RecordRequest
    from compute_ops.core.rent_types import Askers, RentRequest, RentResult
    from compute_ops.core.waiting import Waiting


def rent(
    session: VastSession, request: RentRequest, tools: RentalTools, askers: Askers
) -> RentResult:
    """Rent exactly the named quote and wait until it is ready or settled.

    Spends money. Read ``status``: only ``RENTED`` is a ready rental. Raises
    ``SelectionError`` while instance creation on Vast is not verified.
    """
    wiring = VastRentalWiring(
        session.client,
        session.verify,
        tools.read_key,
        tools.private_key_path,
        tools.waiting,
        tools.runner,
        tools.reader,
        session.instance_creation,
    )
    return rent_vast(wiring, session.state, request, askers)


def adopt(
    session: VastSession, request: AdoptRequest, confirmation: Confirmation
) -> AdoptionResult:
    """Record an existing resource after an interactive answer; advance is refused."""
    local = session.local
    access = VastAdoptionAccess(
        session.client, session.verify, local.root, local.clock, local.tool
    )
    return adopt_recorded(vast_adoption(access, confirmation), request)


def forget(
    session: VastSession, target: Target, confirmation: Confirmation
) -> list[str]:
    """Discard the record of a resource proven absent, and return what went."""
    port = VastDeletionPort(session.client)
    return forget_vanished(port, session.state, target, confirmation)


def settle_attempt(
    session: VastSession,
    attempt_id: str,
    confirmation: Confirmation,
    waiting: Waiting,
) -> None:
    """Settle one unresolved creation from fresh listings; nothing is created."""
    request = Request(attempt_id, confirmation, waiting)
    settle_vast_attempt(session.client, session.state, request)


def record_host_key(
    session: VastSession,
    request: RecordRequest,
    tools: HostKeyTools,
    confirmation: Confirmation,
) -> RecordOutcome:
    """Pin the independently verified key a recorded instance presents."""
    port = VastHostKeyPort(session.client, tools.observe, tools.reader, tools.workspace)
    recording = HostKeyRecording(session.state, port, tools.reader, confirmation)
    try:
        return record_presented(recording, request)
    except InstanceAbsentError:
        target = Target(request.instance, ResourceKind.INSTANCE)
        raise TargetGoneError(target) from None
