#!/usr/bin/env python3
# Drive Vast mutation acknowledgement and rejection evidence without live effects.
"""One provider response must not authorize a replay or a false acknowledgement."""

from functools import partial

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok, rate_limited, refused

from compute_ops.providers.base.provider_failures import (
    FailureCause,
    RejectionCertainty,
)
from compute_ops.providers.base.provider_outcomes import DestroyResult
from compute_ops.providers.vast.retry_errors import AmbiguousOutcomeError
from compute_ops.providers.vast.vast_errors import (
    MalformedResponseError,
)
from compute_ops.providers.vast.vast_instances import create_instance, destroy_instance
from compute_ops.providers.vast.vast_volumes import create_volume, destroy_volume


@pytest.mark.parametrize("resource", ["instance", "volume"])
def test_ambiguous_rate_limit_never_resends_a_create(resource: str) -> None:
    transport = ScriptedTransport([rate_limited()])
    client = scripted_client(transport)
    send = (
        partial(create_instance, client, 7, {})
        if resource == "instance"
        else partial(create_volume, client, 7, 64, "attempt")
    )
    with pytest.raises(AmbiguousOutcomeError) as failure:
        send()
    assert failure.value.provider_failure.cause is FailureCause.RATE_LIMIT
    assert failure.value.provider_failure.rejection is RejectionCertainty.UNKNOWN
    assert len(transport.requests) == 1


@pytest.mark.parametrize(
    "reply",
    [
        '{"success": false, "new_contract": 42}',
        '{"new_contract": 42}',
        '{"success": true, "new_contract": 0}',
        '{"success": 1, "new_contract": 42}',
    ],
)
def test_a_number_without_affirmative_success_is_not_a_created_instance(
    reply: str,
) -> None:
    transport = ScriptedTransport([ok(reply)])
    with pytest.raises(MalformedResponseError) as failure:
        create_instance(scripted_client(transport), 7, {})
    assert failure.value.provider_failure.rejection is RejectionCertainty.UNKNOWN
    assert len(transport.requests) == 1


def test_missing_or_unacknowledged_delete_never_reports_deleted() -> None:
    transport = ScriptedTransport(
        [refused(404, "missing", "target not found"), ok('{"success":false}')]
    )
    client = scripted_client(transport)
    reply = destroy_instance(client, 19)
    assert reply.result is DestroyResult.NOT_FOUND
    assert reply.not_found is not None
    assert reply.not_found.status == 404
    with pytest.raises(MalformedResponseError):
        destroy_volume(client, 19)
    assert [request.method for request in transport.requests] == ["DELETE", "DELETE"]
