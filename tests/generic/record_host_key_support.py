#!/usr/bin/env python3
# Run a host-key recording on a scene and prove what a refusal left alone.
"""A refusal keeps stamp, key row, intent and slot file exactly as they were."""

from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from host_key_state import frozen
from state_fixtures import viewed

from compute_ops.core.host_key_record_types import RecordRequest
from compute_ops.core.record_host_key import record_host_key
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.host_key_recording import vast_recording

if TYPE_CHECKING:
    from host_key_scene import Scene

    from compute_ops.core.host_key_record_types import RecordOutcome
    from compute_ops.core.state.readiness import Readiness


def want(
    this: Scene, expected: str = "SHA256:first", replaces: str | None = None
) -> RecordRequest:
    """Ask to record ``expected`` for the scene's instance, moving ``replaces``."""
    return RecordRequest(this.held.identity, expected, replaces)


def record(
    this: Scene, operator: Operator | None = None, request: RecordRequest | None = None
) -> RecordOutcome:
    """Record through the Vast adapter, answered by ``operator`` at a terminal."""
    ask = (Operator() if operator is None else operator).confirmation()
    return record_host_key(vast_recording(this.access, ask), request or want(this))


def refuses(
    this: Scene,
    match: str,
    operator: Operator | None = None,
    request: RecordRequest | None = None,
    error: type[Exception] = StateError,
) -> None:
    """Expect this refusal and prove nothing local was changed by it."""
    before = frozen(this)
    with pytest.raises(error, match=match):
        record(this, operator, request)
    assert frozen(this) == before


def readiness_of(this: Scene) -> Readiness | None:
    """Read the rental's historical readiness, which recording must not touch."""
    attempt = this.held.instance.attempt_id
    if attempt is None:
        return None
    with viewed(this.root) as db:
        return readiness(db, attempt)
