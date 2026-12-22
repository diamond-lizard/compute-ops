#!/usr/bin/env python3
# Check recording refuses what it cannot verify or was not asked for, changing nothing.
"""Advance consent, decline, end of input and a key the endpoint does not present."""

import io
from typing import TYPE_CHECKING

import pytest
from adoption_fixtures import Operator
from host_key_state import frozen
from record_host_key_fixtures import bare
from record_host_key_support import refuses, want

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.host_key_record_types import RecordRequest
from compute_ops.core.record_host_key import record_host_key
from compute_ops.core.state.schema import StateError
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.vast.host_key_recording import vast_recording

if TYPE_CHECKING:
    from pathlib import Path


def test_advance_consent_is_refused_before_anything_is_read(tmp_path: Path) -> None:
    this, out = bare(tmp_path), io.StringIO()
    before = frozen(this)
    ask = Confirmation(given_in_advance=True, output=out, input_stream=io.StringIO())
    with pytest.raises(StateError, match="interactive answer"):
        record_host_key(vast_recording(this.access, ask), want(this))
    assert (this.verifier.clients, this.observer.calls, out.getvalue()) == ([], [], "")
    assert frozen(this) == before


@pytest.mark.parametrize("reply", ["no", None])
def test_a_decline_or_the_end_of_input_records_nothing(
    tmp_path: Path, reply: str | None
) -> None:
    this, operator = bare(tmp_path), Operator(reply)
    refuses(this, "declined", operator)
    assert operator.asked == 1


def test_a_key_the_endpoint_does_not_present_is_refused_unasked(
    tmp_path: Path,
) -> None:
    this, operator = bare(tmp_path), Operator()
    request = want(this, "SHA256:other")
    refuses(this, "not provably", operator, request, UnverifiedPinError)
    assert operator.asked == 0


def test_a_replaced_fingerprint_needs_a_recorded_key_to_replace(
    tmp_path: Path,
) -> None:
    this, operator = bare(tmp_path), Operator()
    refuses(this, "No key is recorded", operator, want(this, replaces="SHA256:old"))
    assert operator.asked == 0


def test_another_provider_than_the_account_is_refused(tmp_path: Path) -> None:
    this = bare(tmp_path)
    request = RecordRequest(ResourceId("other", "9"), "SHA256:first")
    refuses(this, "another provider", request=request)
